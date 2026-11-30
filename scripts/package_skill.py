"""Assemble an installable Skill with static dashboard, Runtime and MCP adapter."""

from pathlib import Path
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[1]


def main():
    if not (ROOT / "dist/index.html").is_file():
        raise SystemExit("请先执行 npm run build")
    dest = (
        Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "release/acx-skill-0.2.0.zip"
    )
    dest.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(dest, "w", zipfile.ZIP_DEFLATED) as z:
        for source, base in [
            (ROOT / "skills/acx", ROOT / "skills/acx"),
            (ROOT / "acx", ROOT),
            (ROOT / "dist", ROOT),
            (ROOT / "adapters", ROOT),
        ]:
            for p in sorted(source.rglob("*")):
                if p.is_file() and "__pycache__" not in p.parts:
                    z.write(p, "acx/" + str(p.relative_to(base)))
        for name in (
            "README.md",
            "requirements.txt",
            "docs/API.md",
            "docs/THIRD_PARTY.txt",
            "docs/ACCEPTANCE.md",
        ):
            z.write(ROOT / name, "acx/" + name)
    print(dest)


if __name__ == "__main__":
    main()
