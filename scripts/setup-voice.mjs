// Optional, once: install Chatterbox Telugu on this computer (about 5 GB). Safe to run again.
import { execFileSync } from "node:child_process";
import fs from "node:fs";
import path from "node:path";
import { PYTHON, ROOT, TTS_DIR, TTS_PYTHON } from "./common.mjs";

const run = (command, args) => execFileSync(command, args, { stdio: "inherit", cwd: TTS_DIR, env: { ...process.env, PYTHONUTF8: "1" } });
const pip = (...args) => run(TTS_PYTHON, ["-m", "pip", "install", "--no-cache-dir", "--disable-pip-version-check", "-q", ...args]);

if (!fs.existsSync(PYTHON) || !fs.existsSync(path.join(ROOT, ".env"))) {
  console.error("Run `npm run setup` first.");
  process.exit(1);
}
if (!fs.existsSync(TTS_PYTHON)) run(PYTHON, ["-m", "venv", path.join(TTS_DIR, ".venv")]);
console.log("Installing packages…");
pip("-r", "requirements-cpu.txt");
const chatterbox = fs.readFileSync(path.join(TTS_DIR, "requirements.txt"), "utf8").match(/^chatterbox-tts @ .+$/m)[0].trim();
pip("--no-deps", chatterbox);
console.log("Downloading the Telugu model (3.2 GB)…");
run(TTS_PYTHON, ["-c", `
import re, pathlib
from huggingface_hub import snapshot_download
code = pathlib.Path("main.py").read_text(encoding="utf8")
find = lambda name: re.search(rf'^{name} = "(.+?)"', code, re.M)[1]
snapshot_download(find("REPO"), revision=find("REVISION"), local_dir="models/chatterbox-telugu")
`]);
console.log("\nReady. Set CHATTERBOX_URL=local in .env, then run: npm start");
