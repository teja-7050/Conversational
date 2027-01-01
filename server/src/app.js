// The public web server: serves the React app, keeps the session and admin cookies,
// limits request rates, and is the only client of the private Python AI service.
import { createHmac, randomUUID, timingSafeEqual } from "node:crypto";
import path from "node:path";
import { Readable } from "node:stream";
import { pipeline } from "node:stream/promises";
import cookieParser from "cookie-parser";
import express from "express";
import rateLimit from "express-rate-limit";
import { ROOT } from "./config.js";

const DAY = 24 * 60 * 60 * 1000;
const ADMIN_HOURS = 8;

export function createApp(config) {
  if (!config.internalKey || !config.adminPassword) {
    throw new Error("INTERNAL_KEY and ADMIN_PASSWORD must be set. Run `npm run setup` first.");
  }
  const app = express();
  app.disable("x-powered-by");
  app.use(cookieParser());
  app.use((req, res, next) => {
    res.set({
      "X-Content-Type-Options": "nosniff",
      "Referrer-Policy": "same-origin",
      "X-Frame-Options": "SAMEORIGIN",
      "Content-Security-Policy":
        "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; font-src 'self' data:; object-src 'none'; base-uri 'self'; frame-ancestors 'self'",
    });
    // Chrome's built-in PDF viewer does not open under this policy, so the PDF replies go without it.
    if (req.path.startsWith("/api/files/")) res.removeHeader("Content-Security-Policy");
    next();
  });

  const cookie = { httpOnly: true, sameSite: "strict", secure: config.secureCookies, path: "/" };
  const limit = (max, minutes = 1) =>
    rateLimit({ windowMs: minutes * 60_000, limit: max, standardHeaders: true, legacyHeaders: false, message: { error: "too_many_requests" } });

  // ------------------------------------------------------------ proxy to the AI service

  /** Forward a request to the AI service and stream the reply back unchanged. */
  async function forward(req, res, target, { body, headers = {} } = {}) {
    const abort = new AbortController();
    res.on("close", () => abort.abort());
    let reply;
    try {
      reply = await fetch(config.aiUrl + target, {
        method: req.method,
        headers: { "X-Internal-Key": config.internalKey, ...headers },
        body,
        duplex: body ? "half" : undefined,
        signal: abort.signal,
      });
    } catch (error) {
      if (abort.signal.aborted) return;
      console.error("AI service:", error.cause?.code || error.message);
      return res.status(503).json({ error: "ai_service_unavailable" });
    }
    res.status(reply.status);
    for (const name of ["content-type", "content-length", "content-disposition"]) {
      if (reply.headers.has(name)) res.set(name, reply.headers.get(name));
    }
    res.set("Cache-Control", "no-store");
    if (!reply.body) return res.end();
    await pipeline(Readable.fromWeb(reply.body), res).catch(() => {}); // the browser went away
  }

  const upload = (req) => ({ body: Readable.toWeb(req), headers: { "Content-Type": req.headers["content-type"] || "" } });

  // ------------------------------------------------------------ conversation

  // Each browser gets a random session id that page scripts cannot read.
  function session(req, res, next) {
    const existing = req.cookies.sid;
    req.sid = /^[0-9a-f-]{36}$/.test(existing ?? "") ? existing : randomUUID();
    res.cookie("sid", req.sid, { ...cookie, maxAge: 7 * DAY });
    next();
  }

  app.get("/api/status", (req, res) => forward(req, res, "/health"));
  app.post("/api/turn", limit(20), session, (req, res) => forward(req, res, `/turn?session_id=${req.sid}`, upload(req)));
  app.get("/api/history", session, (req, res) => forward(req, res, `/history/${req.sid}`));
  app.delete("/api/history", session, (req, res) => {
    res.clearCookie("sid", cookie);
    return forward(req, res, `/history/${req.sid}`);
  });
  app.get("/api/audio/:name", (req, res) => forward(req, res, `/audio/${encodeURIComponent(req.params.name)}`));
  app.get("/api/files/:id", (req, res) => forward(req, res, `/documents/${encodeURIComponent(req.params.id)}/file`));

  // ------------------------------------------------------------ administration

  const sign = (text) => createHmac("sha256", config.internalKey + config.adminPassword).update(text).digest("hex");
  const same = (a, b) => {
    const [x, y] = [a, b].map((value) => createHmac("sha256", config.internalKey).update(String(value)).digest());
    return timingSafeEqual(x, y);
  };
  const isAdmin = (req) => {
    const [expires, signature] = String(req.cookies.admin ?? "").split(".");
    return Number(expires) > Date.now() && same(signature, sign(expires));
  };

  const admin = express.Router();
  admin.post("/login", limit(10, 15), express.json({ limit: "2kb" }), (req, res) => {
    if (typeof req.body?.password !== "string" || !same(req.body.password, config.adminPassword)) {
      return res.status(401).json({ error: "wrong_password" });
    }
    const expires = String(Date.now() + ADMIN_HOURS * 60 * 60 * 1000);
    res.cookie("admin", `${expires}.${sign(expires)}`, { ...cookie, maxAge: ADMIN_HOURS * 60 * 60 * 1000 });
    res.sendStatus(204);
  });
  admin.post("/logout", (req, res) => res.clearCookie("admin", cookie).sendStatus(204));
  admin.use((req, res, next) => (isAdmin(req) ? next() : res.status(401).json({ error: "login_required" })));
  admin.get("/documents", (req, res) => forward(req, res, "/documents"));
  admin.post("/documents", (req, res) => forward(req, res, "/documents", upload(req)));
  admin.post("/documents/:id/reindex", (req, res) => forward(req, res, `/documents/${encodeURIComponent(req.params.id)}/reindex`));
  admin.delete("/documents/:id", (req, res) => forward(req, res, `/documents/${encodeURIComponent(req.params.id)}`));
  admin.get("/turns", (req, res) => forward(req, res, "/turns"));
  app.use("/api/admin", admin);

  // ------------------------------------------------------------ website

  app.use("/api", (req, res) => res.status(404).json({ error: "not_found" }));
  const site = path.join(ROOT, "web", "dist");
  app.use(express.static(site));
  app.get(["/", "/admin"], (req, res) => res.sendFile(path.join(site, "index.html")));
  return app;
}
