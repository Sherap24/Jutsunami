// Node launcher so `npm run <script>` works on a Python project.
// Finds or creates a virtual environment, installs dependencies once, then runs the command.
// Set JUTSUNAMI_VENV to keep the virtual environment outside a cloud-synced folder (e.g. OneDrive).
import { spawnSync } from "node:child_process";
import { existsSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const root = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const win = process.platform === "win32";
const venv = process.env.JUTSUNAMI_VENV ? resolve(process.env.JUTSUNAMI_VENV) : join(root, ".venv");
const venvPython = join(venv, win ? "Scripts/python.exe" : "bin/python");
const [task = "dev", ...rest] = process.argv.slice(2);

function run(cmd, args, options = {}) {
  const result = spawnSync(cmd, args, { cwd: root, stdio: "inherit", ...options });
  if (result.error) return { status: 1, error: result.error };
  return result;
}

function quiet(cmd, args) {
  return spawnSync(cmd, args, { cwd: root, encoding: "utf8" });
}

function findPython() {
  const candidates = win
    ? [["py", ["-3.12"]], ["py", ["-3.11"]], ["python", []], ["python3", []]]
    : [["python3.12", []], ["python3.11", []], ["python3", []]];
  for (const [cmd, pre] of candidates) {
    const r = quiet(cmd, [...pre, "-c", "import sys;print(sys.version_info[:2]>=(3,11) and sys.version_info[:2]<(3,13))"]);
    if (r.status === 0 && r.stdout.trim() === "True") return [cmd, pre];
  }
  return null;
}

function ensureEnvironment(extras) {
  if (!existsSync(venvPython)) {
    const found = findPython();
    if (!found) {
      console.error("Python 3.11 or 3.12 was not found. Install it from python.org and re-run.");
      process.exit(1);
    }
    console.log(`Creating virtual environment at ${venv}`);
    const r = run(found[0], [...found[1], "-m", "venv", venv]);
    if (r.status !== 0) process.exit(r.status ?? 1);
  }
  const checks = ["import jutsunami, cv2, numpy"];
  // A newer mediapipe imports fine but has no `solutions` API, so probe for it explicitly.
  if (extras.includes("vision")) checks.push("import mediapipe as mp", "mp.solutions.holistic", "mp.solutions.selfie_segmentation");
  if (extras.includes("dev")) checks.push("import pytest, ruff");
  const probe = quiet(venvPython, ["-c", checks.join("; ")]);
  if (probe.status !== 0) {
    console.log(`Installing dependencies (${extras.join(", ")}). This needs internet once.`);
    const r = run(venvPython, ["-m", "pip", "install", "-e", `.[${extras.join(",")}]`]);
    if (r.status !== 0) {
      console.error("Dependency installation failed. See the pip output above.");
      process.exit(r.status ?? 1);
    }
  }
}

const tasks = {
  dev: { extras: ["vision"], args: ["-m", "jutsunami"] },
  start: { extras: ["vision"], args: ["-m", "jutsunami"] },
  record: { extras: ["vision"], args: ["-m", "jutsunami", "--record"] },
  setup: { extras: ["vision", "dev", "eval"], args: ["-c", "print('Environment ready.')"] },
  test: { extras: ["vision", "dev"], args: ["-m", "pytest", "-q"] },
  lint: { extras: ["dev"], args: ["-m", "ruff", "check", "."] },
  demo: { extras: ["vision"], args: ["-m", "jutsunami.vfx.demo", "--out", "docs/assets/vfx"] },
  benchmark: { extras: ["vision"], args: ["-m", "jutsunami.vfx.benchmark"] },
  doctor: { extras: ["vision"], args: ["-m", "jutsunami.doctor"] },
};

const spec = tasks[task];
if (!spec) {
  console.error(`Unknown task "${task}". Available: ${Object.keys(tasks).join(", ")}`);
  process.exit(1);
}
ensureEnvironment(spec.extras);
const result = run(venvPython, [...spec.args, ...rest]);
process.exit(result.status ?? 1);
