import path from "node:path";
import { fileURLToPath } from "node:url";

export const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../..");
try {
  process.loadEnvFile(path.join(ROOT, ".env"));
} catch {
  // In Docker the variables come from the environment instead.
}

const env = process.env;
export const config = {
  port: Number(env.PORT || 3000),
  aiUrl: env.AI_URL || `http://127.0.0.1:${env.AI_PORT || 8000}`,
  internalKey: env.INTERNAL_KEY || "",
  adminPassword: env.ADMIN_PASSWORD || "",
  secureCookies: env.SECURE_COOKIES === "1", // set to 1 when served over HTTPS
};
