// Start the AI service and the web server together (and the Chatterbox voice if it runs here);
// stopping one stops all.
import { spawn } from "node:child_process";
import fs from "node:fs";
import path from "node:path";
import { AI_DIR, PYTHON, ROOT, TTS_DIR, TTS_PYTHON } from "./common.mjs";

if (!fs.existsSync(path.join(ROOT, ".env")) || !fs.existsSync(PYTHON)) {
  console.error("Run `npm run setup` first.");
  process.exit(1);
}
process.loadEnvFile(path.join(ROOT, ".env"));
const dev = process.argv.includes("--dev");

const services = [
  ["ai", PYTHON, ["-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", process.env.AI_PORT || "8000"], AI_DIR],
  ["web", process.execPath, [...(dev ? ["--watch"] : []), "src/index.js"], path.join(ROOT, "server")],
  ...(dev ? [["vite", process.execPath, [path.join(ROOT, "node_modules/vite/bin/vite.js")], path.join(ROOT, "web")]] : []),
];

let stopping = false;
const children = [];

function launch([name, command, args, cwd, env]) {
  const child = spawn(command, args, { cwd, stdio: "inherit", env: { ...process.env, PYTHONUTF8: "1", ...env } });
  children.push(child);
  child.on("exit", (code) => {
    if (!stopping) console.error(`The ${name} process stopped (code ${code}).`);
    stop(code ?? 1);
  });
}

function stop(code = 0) {
  if (stopping) return;
  stopping = true;
  for (const child of children) child.kill();
  process.exitCode = code;
}
process.on("SIGINT", () => stop());
process.on("SIGTERM", () => stop());

if (process.env.CHATTERBOX_URL?.trim() === "local") {
  if (!fs.existsSync(TTS_PYTHON)) {
    console.error("Run `npm run setup:voice` first, or empty CHATTERBOX_URL in .env.");
    process.exit(1);
  }
  const port = process.env.TTS_PORT || "8100";
  launch(["voice", TTS_PYTHON, ["-W", "ignore", "-m", "uvicorn", "main:app", "--host", "127.0.0.1", "--port", port], TTS_DIR,
    { TTS_API_KEY: process.env.INTERNAL_KEY }]);
  console.log("Loading the Chatterbox voice. This can take a minute…");
  while (!stopping && !(await fetch(`http://127.0.0.1:${port}/health`).then((r) => r.ok, () => false)))
    await new Promise((resolve) => setTimeout(resolve, 1000));
}
if (!stopping) services.forEach(launch);
