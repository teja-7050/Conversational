import assert from "node:assert/strict";
import http from "node:http";
import { after, before, test } from "node:test";
import { createApp } from "../src/app.js";

let ai, web, base;
const seen = [];
const listen = (handler) => new Promise((done) => { const s = http.createServer(handler).listen(0, "127.0.0.1", () => done(s)); });

before(async () => {
  ai = await listen((req, res) => {
    let body = "";
    req.on("data", (d) => (body += d)).on("end", () => {
      seen.push({ method: req.method, url: req.url, key: req.headers["x-internal-key"], body });
      res.setHeader("Content-Type", "application/json");
      res.end("[]");
    });
  });
  web = await listen(createApp({ aiUrl: `http://127.0.0.1:${ai.address().port}`, internalKey: "secret", adminPassword: "pass" }));
  base = `http://127.0.0.1:${web.address().port}`;
});
after(() => { ai.close(); web.close(); });

test("a question is forwarded with the session id and the internal key", async () => {
  const form = new FormData();
  form.set("text", "ఫీజు ఎంత?");
  const reply = await fetch(`${base}/api/turn`, { method: "POST", body: form });
  assert.equal(reply.status, 200);
  const sid = reply.headers.get("set-cookie").match(/sid=([^;]+)/)[1];
  assert.match(reply.headers.get("set-cookie"), /HttpOnly/);
  assert.equal(seen.at(-1).url, `/turn?session_id=${sid}`);
  assert.equal(seen.at(-1).key, "secret");
  assert.match(seen.at(-1).body, /ఫీజు ఎంత/);
});

test("admin routes need a login", async () => {
  const count = seen.length;
  for (const [method, path] of [["GET", "documents"], ["POST", "documents"], ["DELETE", "documents/x"], ["GET", "turns"]]) {
    assert.equal((await fetch(`${base}/api/admin/${path}`, { method })).status, 401);
  }
  const future = Date.now() + 1e6;
  assert.equal((await fetch(`${base}/api/admin/turns`, { headers: { cookie: `admin=${future}.forged` } })).status, 401);
  assert.equal(seen.length, count, "nothing reached the AI service");
});

test("the right password opens the admin routes", async () => {
  const login = (password) => fetch(`${base}/api/admin/login`, {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ password }) });
  assert.equal((await login("wrong")).status, 401);
  const cookie = (await login("pass")).headers.get("set-cookie").split(";")[0];
  assert.equal((await fetch(`${base}/api/admin/documents`, { headers: { cookie } })).status, 200);
});

test("ids cannot escape their path", async () => {
  await fetch(`${base}/api/files/..%2F..%2Fturns`);
  assert.equal(seen.at(-1).url, "/documents/..%2F..%2Fturns/file");
});

test("a stopped AI service gives a clear error", async () => {
  const lone = await listen(createApp({ aiUrl: "http://127.0.0.1:1", internalKey: "k", adminPassword: "p" }));
  const reply = await fetch(`http://127.0.0.1:${lone.address().port}/api/status`);
  assert.deepEqual([reply.status, await reply.json()], [503, { error: "ai_service_unavailable" }]);
  lone.close();
});
