import path from "node:path";
import { fileURLToPath } from "node:url";

export const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
export const AI_DIR = path.join(ROOT, "ai-service");
export const TTS_DIR = path.join(ROOT, "tts-service");
export const WINDOWS = process.platform === "win32";
export const PYTHON = path.join(AI_DIR, ".venv", WINDOWS ? "Scripts/python.exe" : "bin/python");
export const TTS_PYTHON = path.join(TTS_DIR, ".venv", WINDOWS ? "Scripts/python.exe" : "bin/python");
