"""Open an existing console or start the packaged local Runtime in the background."""

import argparse
import json
import os
import subprocess
import sys
import time
import urllib.request
import webbrowser
from pathlib import Path


def healthy(url):
    try:
        with urllib.request.urlopen(url + "/api/health", timeout=1) as response:
            return json.load(response).get("service") == "ACX"
    except (OSError, ValueError):
        return False


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--no-browser", action="store_true")
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    url = f"http://127.0.0.1:{args.port}"
    if not healthy(url):
        roots = [Path(os.environ["ACX_HOME"])] if os.environ.get("ACX_HOME") else []
        roots.extend(Path(__file__).resolve().parents)
        root = next(
            (
                r
                for r in roots
                if (r / "acx/server.py").is_file() and (r / "dist/index.html").is_file()
            ),
            None,
        )
        if not root:
            raise SystemExit(
                "未找到已构建的 Runtime。请使用完整离线包，或在仓库执行 npm ci 和 npm run build。"
            )
        folder = Path(os.environ.get("ACX_DATA", str(Path.home() / ".acx")))
        folder.mkdir(parents=True, exist_ok=True, mode=0o700)
        with (folder / "runtime.log").open("ab") as log:
            kwargs = (
                {
                    "creationflags": subprocess.DETACHED_PROCESS
                    | subprocess.CREATE_NEW_PROCESS_GROUP
                }
                if os.name == "nt"
                else {"start_new_session": True}
            )
            runtime_env = os.environ.copy()
            runtime_env.setdefault("ACX_HOST_PROJECT_DIR", str(Path.cwd()))
            proc = subprocess.Popen(
                [sys.executable, "-m", "acx.server", "--port", str(args.port)],
                cwd=root,
                env=runtime_env,
                stdin=subprocess.DEVNULL,
                stdout=log,
                stderr=log,
                **kwargs,
            )
        for _ in range(50):
            if healthy(url):
                break
            if proc.poll() is not None:
                raise SystemExit("Runtime 启动失败，详情见数据目录 runtime.log")
            time.sleep(0.1)
        else:
            raise SystemExit("等待 Runtime 超时")
    print(url)
    if not args.no_browser:
        webbrowser.open_new(url)


if __name__ == "__main__":
    main()
