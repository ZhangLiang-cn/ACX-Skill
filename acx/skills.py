"""Discover static Agent Skills metadata; installation never executes package code."""

import re


def install(store, data):
    text = data.get("manifest", "").replace("\r\n", "\n").strip()
    parts = text.split("\n---\n", 1)
    if not text.startswith("---\n") or len(parts) != 2 or not parts[1].strip():
        raise ValueError("请导入包含 YAML 头和正文的 SKILL.md")
    fields = {}
    for line in parts[0].splitlines()[1:]:
        k, sep, v = line.partition(":")
        if sep:
            fields[k.strip()] = v.strip().strip("\"'")
    name, desc = fields.get("name", ""), fields.get("description", "")
    if (
        not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", name)
        or len(name) > 64
        or not desc
    ):
        raise ValueError("技能名称或描述无效，当前支持单行描述")
    existing = next((x for x in store.all("skills") if x["name"] == name), None)
    return store.put(
        "skills",
        {
            "name": name,
            "description": desc,
            "version": data.get("version", "未声明"),
            "enabled": True,
            "tags": data.get("tags", ""),
            "permissions": data.get("permissions", "仅发现"),
            "dependencies": data.get("dependencies", ""),
            "manifest": text,
        },
        existing["id"] if existing else None,
    )
