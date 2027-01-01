import { execFileSync } from "node:child_process";
import { fileURLToPath } from "node:url";

export const PORT = 8017;
export const SERVER_ENV = {
  VITALBOARD_DATABASE_URL: "postgresql+psycopg://postgres:test@127.0.0.1:55432/vitalboard_e2e_test",
  VITALBOARD_PUBLIC_URL: `http://localhost:${PORT}`,
  VITALBOARD_PORT: String(PORT),
  VITALBOARD_STATIC_DIR: fileURLToPath(new URL("../dist", import.meta.url)),
  VITALBOARD_UPLOAD_DIR: "/tmp/vitalboard-e2e-uploads",
};

/** Ruft die Kommandozeile gegen dieselbe Datenbank wie der Testserver auf. */
export function cli(...args: string[]): string {
  return execFileSync("uv", ["run", "vitalboard", ...args], {
    cwd: fileURLToPath(new URL("../../backend", import.meta.url)),
    env: { ...process.env, ...SERVER_ENV },
    encoding: "utf8",
  }).trim();
}
