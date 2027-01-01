// One-time setup: settings file, Python environment, models and the website build. Safe to run again.
import { execFileSync, spawnSync } from "node:child_process";
import { randomBytes } from "node:crypto";
import fs from "node:fs";
import path from "node:path";
import { AI_DIR, PYTHON, ROOT, WINDOWS } from "./common.mjs";

const run = (command, args, options = {}) => execFileSync(command, args, { stdio: "inherit", cwd: ROOT, ...options });

const envFile = path.join(ROOT, ".env");
if (!fs.existsSync(envFile)) {
  const text = fs.readFileSync(path.join(ROOT, ".env.example"), "utf8")
    .replace(/^# Copied to[\s\S]*?\n\n/, "# Private settings. Never commit or share this file.\n\n")
    .replace(/^INTERNAL_KEY=$/m, `INTERNAL_KEY=${randomBytes(32).toString("hex")}`)
    .replace(/^ADMIN_PASSWORD=$/m, `ADMIN_PASSWORD=${randomBytes(9).toString("base64url")}`);
  fs.writeFileSync(envFile, text);
  console.log("Created .env with a new admin password.");
}

if (!fs.existsSync(PYTHON)) {
  const candidates = WINDOWS
    ? ["3.13", "3.12", "3.11", "3.10"].map((v) => ["py", [`-${v}`]])
    : ["python3.13", "python3.12", "python3.11", "python3.10"].map((name) => [name, []]);
  const found = candidates.find(([command, args]) => spawnSync(command, [...args, "--version"]).status === 0);
  if (!found) throw new Error("Python 3.10 or newer is needed. Install it from https://www.python.org/downloads/");
  console.log("Creating the Python environment…");
  run(found[0], [...found[1], "-m", "venv", path.join(AI_DIR, ".venv")]);
}
console.log("Checking Python packages…");
run(PYTHON, ["-m", "pip", "install", "--no-cache-dir", "--disable-pip-version-check", "-q", "-r", path.join(AI_DIR, "requirements.txt")]);
run(PYTHON, [path.join(AI_DIR, "download_models.py")]);
console.log("Building the website…");
run("npm", ["run", "build"], { shell: WINDOWS });
console.log("\nReady. Start with: npm start\nThe admin password is ADMIN_PASSWORD in .env");
