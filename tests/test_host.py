import tempfile
import unittest
from pathlib import Path

from acx.host import discover


class HostDiscovery(unittest.TestCase):
    def test_workbuddy_user_skills_plugins_and_connector_skills(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            config = home / ".workbuddy"
            user_skill = config / "skills" / "procurement-helper" / "SKILL.md"
            user_skill.parent.mkdir(parents=True)
            user_skill.write_text(
                "---\nname: procurement-helper\ndescription: 采购流程辅助\nmetadata:\n  version: 1.2.0\n---\n说明",
                encoding="utf-8",
            )
            plugin_skill = (
                config / "plugins" / "cache" / "workbuddy-builtin"
                / "skill-creator" / "0.3.0" / "skills" / "skill-creator" / "SKILL.md"
            )
            plugin_skill.parent.mkdir(parents=True)
            plugin_skill.write_text(
                "---\nname: skill-creator\ndescription: 技能创建\n---\n说明",
                encoding="utf-8",
            )
            connector_skill = config / "connectors" / "skills" / "feishu" / "SKILL.md"
            connector_skill.parent.mkdir(parents=True)
            connector_skill.write_text(
                "---\nname: feishu-helper\ndescription: 飞书连接器\n---\n说明",
                encoding="utf-8",
            )

            result = discover(
                home=home,
                cwd=home / "project",
                environ={"HOME": str(home), "WORKBUDDY_CONFIG_DIR": str(config)},
            )
            names = {item["name"] for item in result["skills"]}
            self.assertEqual(names, {"procurement-helper", "skill-creator", "feishu-helper"})
            self.assertEqual(result["activeHost"], "WorkBuddy")
            self.assertEqual(result["plugins"][0]["name"], "skill-creator")
            self.assertTrue(all(item["status"].startswith("已发现") for item in result["skills"]))
            self.assertTrue(user_skill.exists())
            self.assertTrue(plugin_skill.exists())

    def test_workbuddy_scans_both_user_config_locations(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            dot_skill = home / ".workbuddy" / "skills" / "dot-skill" / "SKILL.md"
            appdata = home / "AppData" / "Roaming"
            app_skill = (
                appdata / "Tencent" / "CodeBuddy" / "workbuddy"
                / "skills" / "app-skill" / "SKILL.md"
            )
            for path, name in ((dot_skill, "dot-skill"), (app_skill, "app-skill")):
                path.parent.mkdir(parents=True)
                path.write_text(
                    f"---\\nname: {name}\\ndescription: test\\n---\\n正文",
                    encoding="utf-8",
                )
            result = discover(
                home=home,
                cwd=home / "project",
                environ={"HOME": str(home), "APPDATA": str(appdata)},
            )
            names = {item["name"] for item in result["skills"]}
            self.assertIn("dot-skill", names)
            self.assertIn("app-skill", names)
            self.assertEqual(result["activeHost"], "WorkBuddy")

    def test_other_agent_skill_directories_are_detected(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            claude = home / ".claude" / "skills" / "writer" / "SKILL.md"
            claude.parent.mkdir(parents=True)
            claude.write_text(
                "---\nname: writer\ndescription: 写作\n---\n正文",
                encoding="utf-8",
            )
            codex = home / ".agents" / "skills" / "reviewer" / "SKILL.md"
            codex.parent.mkdir(parents=True)
            codex.write_text(
                "---\nname: reviewer\ndescription: 审查\n---\n正文",
                encoding="utf-8",
            )
            result = discover(home=home, cwd=home / "project", environ={"HOME": str(home)})
            self.assertIn("Claude", [item["name"] for item in result["platforms"]])
            self.assertIn("Codex", [item["name"] for item in result["platforms"]])
            self.assertEqual({item["name"] for item in result["skills"]}, {"writer", "reviewer"})

    def test_claude_plugin_cache_is_discovered_as_installed_plugin(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            plugin = (
                home / ".claude" / "plugins" / "cache" / "official"
                / "review-tools" / "2.1.0"
            )
            skill = plugin / "skills" / "reviewer" / "SKILL.md"
            skill.parent.mkdir(parents=True)
            skill.write_text(
                "---\nname: reviewer\ndescription: 代码审查\n---\n正文",
                encoding="utf-8",
            )
            result = discover(home=home, cwd=home / "project", environ={"HOME": str(home)})
            self.assertIn("Claude", [item["name"] for item in result["platforms"]])
            self.assertTrue(any(item["name"] == "review-tools" for item in result["plugins"]))
            self.assertTrue(any(item["name"] == "reviewer" for item in result["skills"]))

    def test_project_skills_use_host_project_environment(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp) / "home"
            project = Path(tmp) / "workspace"
            skill = project / ".workbuddy" / "skills" / "project-helper" / "SKILL.md"
            skill.parent.mkdir(parents=True)
            skill.write_text(
                "---\\nname: project-helper\\ndescription: project skill\\n---\\n正文",
                encoding="utf-8",
            )
            result = discover(
                home=home,
                cwd=Path(tmp) / "runtime-package",
                environ={
                    "HOME": str(home),
                    "ACX_HOST_PROJECT_DIR": str(project),
                },
            )
            self.assertTrue(any(item["name"] == "project-helper" for item in result["skills"]))

    def test_preview_never_scans_host_directories(self):
        result = discover(preview=True)
        self.assertEqual(result["platforms"], [])
        self.assertEqual(result["skills"], [])
        self.assertTrue(result["preview"])


if __name__ == "__main__":
    unittest.main()
