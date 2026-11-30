"""Read-only discovery of Agent hosts, installed Skills and WorkBuddy plugins."""

import hashlib
import json
import os
import re
from datetime import UTC, datetime
from pathlib import Path

SKIP_DIRS = {
    ".git", ".venv", "venv", "__pycache__", "node_modules", ".idea",
    ".pytest_cache", ".mypy_cache", "dist", "build",
}
MAX_DEPTH = 5
MAX_MANIFEST_BYTES = 256_000


def _home(env):
    raw = env.get("USERPROFILE") or env.get("HOME")
    return Path(raw).expanduser() if raw else Path.home()


def _workbuddy_homes(home, env):
    if env.get("WORKBUDDY_CONFIG_DIR"):
        return [Path(env["WORKBUDDY_CONFIG_DIR"]).expanduser()]
    candidates = [
        home / ".workbuddy",
        Path(env["APPDATA"]) / "Tencent" / "CodeBuddy" / "workbuddy"
        if env.get("APPDATA") else None,
        Path(env["APPDATA"]) / "WorkBuddy" if env.get("APPDATA") else None,
        home / "Library" / "Application Support" / "Tencent" / "CodeBuddy" / "workbuddy",
    ]
    existing = [path for path in candidates if path and path.is_dir()]
    return existing or [home / ".workbuddy"]


def _read_text(path):
    try:
        if path.stat().st_size > MAX_MANIFEST_BYTES:
            return ""
        return path.read_text(encoding="utf-8", errors="replace")
    except (OSError, ValueError):
        return ""


def _frontmatter(text):
    if not text.startswith("---\n"):
        return "", {}
    end = text.find("\n---", 4)
    if end < 0:
        return "", {}
    header = text[4:end]
    fields = {}
    for key in ("name", "description", "version", "tags", "keywords"):
        match = re.search(r"(?m)^" + key + r":\s*(.*?)\s*$", header)
        if match:
            fields[key] = match.group(1).strip().strip("\"'")
    if not fields.get("version"):
        match = re.search(r"(?m)^\s+version:\s*(.*?)\s*$", header)
        if match:
            fields["version"] = match.group(1).strip().strip("\"'")
    return text[end + 4 :].strip(), fields


def _skill(path, host_name, source):
    raw = _read_text(path)
    if not raw:
        return None
    _, fields = _frontmatter(raw)
    folder = path.parent.name
    name = fields.get("name") or folder
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,95}", name):
        name = folder[:96]
    try:
        resolved = str(path.resolve())
    except OSError:
        resolved = str(path)
    return {
        "id": hashlib.sha256(resolved.encode()).hexdigest()[:16],
        "name": name,
        "description": fields.get("description", "未声明技能说明"),
        "version": fields.get("version", "未声明"),
        "host": host_name,
        "source": source,
        "path": resolved,
        "status": "已发现 · 由宿主管理",
        "tags": fields.get("tags") or fields.get("keywords", ""),
    }


def _scan_skills(root, host_name, source):
    found = []
    if not root or not root.is_dir():
        return found
    for current, dirs, files in os.walk(root, followlinks=False):
        current_path = Path(current)
        try:
            depth = len(current_path.relative_to(root).parts)
        except ValueError:
            dirs[:] = []
            continue
        dirs[:] = [
            name for name in dirs
            if name not in SKIP_DIRS and not (current_path / name).is_symlink()
        ]
        if depth >= MAX_DEPTH:
            dirs[:] = []
        if "SKILL.md" in files:
            item = _skill(current_path / "SKILL.md", host_name, source)
            if item:
                found.append(item)
            dirs[:] = []
    return found


def _manifest_name(plugin_dir, version_dir):
    candidates = [
        version_dir / "plugin.json",
        version_dir / ".codebuddy-plugin" / "plugin.json",
        version_dir / "manifest.json",
        version_dir / "package.json",
    ]
    for path in candidates:
        raw = _read_text(path)
        if not raw:
            continue
        try:
            data = json.loads(raw)
        except (ValueError, TypeError):
            continue
        name = data.get("displayName") or data.get("name") or data.get("id")
        version = data.get("version") or version_dir.name
        if isinstance(name, str) and name.strip():
            return name.strip(), str(version)
    return plugin_dir.name, version_dir.name


def _scan_plugin_cache(cache, host_name):
    plugins, skills = [], []
    if not cache.is_dir():
        return plugins, skills
    for marketplace in sorted(cache.iterdir()):
        if not marketplace.is_dir() or marketplace.is_symlink():
            continue
        for plugin_dir in sorted(marketplace.iterdir()):
            if not plugin_dir.is_dir() or plugin_dir.is_symlink():
                continue
            versions = [
                path for path in plugin_dir.iterdir()
                if path.is_dir() and not path.is_symlink()
            ]
            if not versions and (
                (plugin_dir / ".codebuddy-plugin" / "plugin.json").is_file()
                or (plugin_dir / "plugin.json").is_file()
                or (plugin_dir / "skills").is_dir()
            ):
                versions = [plugin_dir]
            for version_dir in sorted(versions):
                name, version = _manifest_name(plugin_dir, version_dir)
                source = (
                    "WorkBuddy 内置插件"
                    if host_name == "WorkBuddy" and marketplace.name == "workbuddy-builtin"
                    else "WorkBuddy 市场插件"
                    if host_name == "WorkBuddy"
                    else f"{host_name} 插件"
                )
                discovered = _scan_skills(version_dir, host_name, source)
                skills.extend(discovered)
                resolved = str(version_dir.resolve())
                plugins.append({
                    "id": hashlib.sha256(resolved.encode()).hexdigest()[:16],
                    "name": name,
                    "marketplace": marketplace.name,
                    "version": version,
                    "source": source,
                    "path": resolved,
                    "skillsCount": len(discovered),
                    "status": "已安装缓存 · 只读",
                })
    return plugins, skills


def _workbuddy_plugins(config_dir):
    plugins, skills = _scan_plugin_cache(
        config_dir / "plugins" / "cache", "WorkBuddy"
    )
    connectors = config_dir / "connectors"
    connector_skills = _scan_skills(connectors / "skills", "WorkBuddy", "WorkBuddy 连接器技能")
    skills.extend(connector_skills)
    if connectors.is_dir():
        for connector in sorted(connectors.iterdir()):
            if connector.is_dir() and connector.name != "skills" and not connector.is_symlink():
                plugins.append({
                    "id": hashlib.sha256(str(connector.resolve()).encode()).hexdigest()[:16],
                    "name": connector.name,
                    "marketplace": "连接器",
                    "version": "由宿主管理",
                    "source": "WorkBuddy 连接器",
                    "path": str(connector.resolve()),
                    "skillsCount": 0,
                    "status": "已发现 · 只读",
                })
    return plugins, skills


def empty_inventory(preview=False):
    return {
        "platforms": [],
        "skills": [],
        "plugins": [],
        "activeHost": "",
        "modelName": "由宿主当前会话提供",
        "scannedAt": datetime.now(UTC).isoformat(timespec="seconds"),
        "preview": preview,
        "note": "预览环境不扫描宿主机器目录。" if preview else "未检测到本地 Agent 宿主目录。",
    }


def discover(*, home=None, cwd=None, environ=None, preview=False):
    """Read host metadata and SKILL.md files only. Never execute plugin code."""
    if preview:
        return empty_inventory(True)
    env = dict(os.environ if environ is None else environ)
    home = Path(home).expanduser() if home else _home(env)
    cwd = Path(
        env.get("ACX_HOST_PROJECT_DIR") or cwd or Path.cwd()
    ).expanduser()
    workbuddy_dirs = _workbuddy_homes(home, env)
    skills, plugins, platforms = [], [], []

    def add_platform(name, scope, roots, config_path=""):
        existing = [root for root in roots if root.is_dir()]
        if not existing and not (config_path and Path(config_path).is_dir()):
            return
        skills_before = len(skills)
        for root in existing:
            skills.extend(_scan_skills(root, name, scope))
        platforms.append({
            "id": name.lower().replace(" ", "-"),
            "name": name,
            "scope": scope,
            "status": "已检测",
            "path": str(existing[0].resolve()) if existing else str(Path(config_path).resolve()),
            "skillsCount": len(skills) - skills_before,
        })

    wb_detected = (
        any(path.is_dir() for path in workbuddy_dirs)
        or bool(env.get("WORKBUDDY_CONFIG_DIR"))
        or (cwd / ".workbuddy" / "skills").is_dir()
    )
    if wb_detected:
        before = len(skills)
        for config_dir in workbuddy_dirs:
            skills.extend(
                _scan_skills(
                    config_dir / "skills", "WorkBuddy", "WorkBuddy 用户技能"
                )
            )
            wb_plugins, wb_skills = _workbuddy_plugins(config_dir)
            plugins.extend(wb_plugins)
            skills.extend(wb_skills)
        skills.extend(
            _scan_skills(cwd / ".workbuddy" / "skills", "WorkBuddy", "WorkBuddy 项目技能")
        )
        platforms.append({
            "id": "workbuddy",
            "name": "WorkBuddy",
            "scope": "用户级与项目级",
            "status": "已检测",
            "path": "；".join(str(path.resolve()) for path in workbuddy_dirs if path.is_dir()),
            "skillsCount": len(skills) - before,
            "pluginsCount": 0,
        })

    definitions = [
        ("Claude", [home / ".claude" / "skills", cwd / ".claude" / "skills"], "Claude Skills"),
        ("Codex", [home / ".agents" / "skills", home / ".codex" / "skills", cwd / ".agents" / "skills"], "Codex / Agent Skills"),
        ("Cursor", [home / ".cursor" / "skills", cwd / ".cursor" / "skills"], "Cursor Skills"),
        ("OpenClaw", [home / ".openclaw" / "skills", cwd / ".openclaw" / "skills"], "OpenClaw Skills"),
        ("CodeBuddy", [home / ".codebuddy" / "skills", cwd / ".codebuddy" / "skills"], "CodeBuddy Skills"),
    ]
    for name, roots, source in definitions:
        existing = [root for root in roots if root.is_dir()]
        if not existing:
            continue
        before = len(skills)
        for root in existing:
            skills.extend(_scan_skills(root, name, source))
        platforms.append({
            "id": name.lower(),
            "name": name,
            "scope": "用户级与项目级",
            "status": "已检测",
            "path": str(existing[0].resolve()),
            "skillsCount": len(skills) - before,
        })

    plugin_roots = {
        "Claude": [home / ".claude" / "plugins" / "cache", cwd / ".claude" / "plugins" / "cache"],
        "Codex": [
            home / ".codex" / "plugins" / "cache",
            home / ".agents" / "plugins" / "cache",
            cwd / ".codex" / "plugins" / "cache",
        ],
        "Cursor": [home / ".cursor" / "plugins" / "cache", cwd / ".cursor" / "plugins" / "cache"],
        "OpenClaw": [home / ".openclaw" / "plugins" / "cache", cwd / ".openclaw" / "plugins" / "cache"],
        "CodeBuddy": [home / ".codebuddy" / "plugins" / "cache", cwd / ".codebuddy" / "plugins" / "cache"],
    }
    for host_name, roots in plugin_roots.items():
        for root in roots:
            found_plugins, found_skills = _scan_plugin_cache(root, host_name)
            if not found_plugins and not found_skills:
                continue
            plugins.extend(found_plugins)
            skills.extend(found_skills)
            platform = next(
                (item for item in platforms if item["name"] == host_name),
                None,
            )
            if platform is None:
                platforms.append({
                    "id": host_name.lower(),
                    "name": host_name,
                    "scope": "插件缓存",
                    "status": "已检测",
                    "path": str(root.resolve()),
                    "skillsCount": 0,
                    "pluginsCount": 0,
                })

    # Shared Agent Skills convention, shown as a host only when no named host owns it.
    shared_roots = [home / ".agents" / "skills", cwd / ".agents" / "skills"]
    if not any(row["name"] == "Codex" for row in platforms):
        existing = [root for root in shared_roots if root.is_dir()]
        if existing:
            before = len(skills)
            for root in existing:
                skills.extend(_scan_skills(root, "通用 Agent Skills", "通用 Agent Skills"))
            platforms.append({
                "id": "agent-skills",
                "name": "通用 Agent Skills",
                "scope": "用户级与项目级",
                "status": "已检测",
                "path": str(existing[0].resolve()),
                "skillsCount": len(skills) - before,
            })

    unique_skills = {}
    for item in skills:
        unique_skills.setdefault(item["id"], item)
    unique_plugins = {}
    for item in plugins:
        unique_plugins.setdefault(item["id"], item)
    for platform in platforms:
        platform["skillsCount"] = sum(
            item["host"] == platform["name"] for item in unique_skills.values()
        )
        platform["pluginsCount"] = sum(
            item["source"].startswith(platform["name"])
            for item in unique_plugins.values()
        )

    active = env.get("ACX_HOST_PLATFORM", "")
    if not active:
        active = next((p["name"] for p in platforms if p["name"] == "WorkBuddy"), "")
        active = active or (platforms[0]["name"] if platforms else "")
    model_name = (
        env.get("ACX_HOST_MODEL_NAME")
        or env.get("WORKBUDDY_MODEL_NAME")
        or "由宿主当前会话提供"
    )
    return {
        "platforms": platforms,
        "skills": list(unique_skills.values()),
        "plugins": list(unique_plugins.values()),
        "activeHost": active,
        "modelName": model_name,
        "scannedAt": datetime.now(UTC).isoformat(timespec="seconds"),
        "preview": False,
        "note": (
            "技能与插件清单只读扫描；启用、禁用、更新和卸载仍由各 Agent 宿主管理。"
            if platforms else
            "未检测到本地 Agent 宿主目录。可在宿主安装 ACX Skill 后重新扫描。"
        ),
    }
