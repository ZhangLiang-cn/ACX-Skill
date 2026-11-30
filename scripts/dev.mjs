import { spawn } from "node:child_process";
import process from "node:process";
const args = process.argv.slice(2);
const backend = spawn(
  process.env.PYTHON || (process.platform === "win32" ? "python" : "python3"),
  [
    "-m",
    "acx.server",
    "--port",
    "8765",
    ...(args.includes("0.0.0.0") ||
    process.env.SITES_MANAGED_LINUX_CONTAINER === "1"
      ? ["--preview"]
      : []),
  ],
  { stdio: "inherit" },
);
const vite = spawn(
  process.execPath,
  ["node_modules/vite/bin/vite.js", ...args],
  { stdio: "inherit" },
);
let closing = false;
function close(code) {
  if (closing) return;
  closing = true;
  backend.kill();
  vite.kill();
  process.exitCode = code || 0;
}
backend.on("exit", close);
vite.on("exit", close);
process.on("SIGTERM", () => close(0));
process.on("SIGINT", () => close(0));
