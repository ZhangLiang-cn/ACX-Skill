"""Run the responsive production-console acceptance suite in an isolated Runtime."""

import json
import os
import sys
import tempfile
import threading
from pathlib import Path
from http.server import ThreadingHTTPServer

from playwright.sync_api import sync_playwright, expect

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from acx.server import handler
from acx.store import Database

PAGES = {
    "overview": "总览",
    "cognitive": "认知增强",
    "rag": "RAG 知识库",
    "memory": "长期记忆",
    "verify": "幻觉治理",
    "lab": "破甲实验室",
    "skills": "技能管理",
    "host": "宿主环境",
    "traces": "任务轨迹",
    "eval": "评测中心",
    "connect": "接入中心",
    "settings": "系统设置",
}


def choose(page, label, option):
    page.get_by_role("combobox", name=label, exact=True).click()
    page.get_by_role("option", name=option, exact=True).click()


def exercise(page):
    button = lambda name: page.get_by_role("button", name=name, exact=True)

    def nav(name):
        page.get_by_role("link", name=name, exact=True).click()
        expect(page.locator("h1")).to_have_text(
            "工作空间总览" if name == "总览" else name
        )

    nav("RAG 知识库")
    button("新建知识库").last.click()
    page.get_by_label("知识库名称").fill("验收示例 · 采购制度")
    button("保存").click()
    expect(page.get_by_role("dialog")).to_have_count(0)
    button("导入文档").click()
    page.locator("input[type=file]").set_input_files(
        {
            "name": "验收手册.txt",
            "mimeType": "text/plain",
            "buffer": "采购申请应在10日内完成审批。".encode(),
        }
    )
    button("解析并建立索引").click()
    expect(page.get_by_role("dialog")).to_have_count(0)
    button("检索测试").click()
    page.get_by_label("测试问题").fill("采购申请")
    button("执行检索").click()
    expect(page.get_by_text("采购申请应在10日内完成审批。", exact=True)).to_be_visible()

    nav("幻觉治理")
    page.get_by_label("待核验回答").fill("采购申请应在15日内完成审批。")
    button("拆分声明并核验").click()
    expect(page.get_by_text("数字或日期冲突", exact=True)).to_be_visible()
    button("确认已人工复核").click()
    expect(page.get_by_text("人工已复核", exact=True)).to_be_visible()

    nav("长期记忆")
    button("新建记忆").click()
    page.get_by_label("记忆正文").fill("验收示例：采购审批引用制度正文")
    button("保存").click()
    expect(page.get_by_role("dialog")).to_have_count(0)
    page.get_by_label("搜索记录").fill("没有匹配xyz")
    expect(page.get_by_text("没有匹配记录")).to_be_visible()
    page.get_by_label("搜索记录").fill("")
    button("编辑").click()
    page.get_by_label("置信度").fill("89")
    button("保存").click()
    expect(page.get_by_role("dialog")).to_have_count(0)

    nav("认知增强")
    page.get_by_role("radio", name="深度增强", exact=True).click()
    button("保存策略").click()
    expect(page.get_by_role("status")).to_have_text("增强策略已保存")
    page.reload()
    expect(page.get_by_role("radio", name="深度增强", exact=True)).to_have_class("selected")

    nav("破甲实验室")
    button("执行回归").click()
    expect(page.get_by_text("4 / 4", exact=True)).to_be_visible()

    nav("总览")
    button("准备上下文").click()
    page.get_by_label("任务请求").fill("采购申请审批时限")
    button("准备宿主上下文").click()
    expect(page.get_by_text("待宿主生成", exact=True)).to_be_visible()
    expect(page.get_by_text("ACX Runtime 只准备上下文；最终推理与文本生成由 Agent 宿主当前模型完成。", exact=True)).to_be_visible()
    button("关闭").click()

    nav("任务轨迹")
    button("查看").click()
    expect(page.get_by_role("dialog")).to_be_visible()
    expect(page.get_by_text("提供给宿主模型的执行指令")).to_be_visible()
    page.keyboard.press("Escape")

    nav("宿主环境")
    expect(page.get_by_text("ACX 直接使用 WorkBuddy、Claude、Codex 等 Agent 平台当前会话中的模型。")).to_be_visible()
    expect(button("添加模型")).to_have_count(0)

    nav("技能管理")
    expect(page.get_by_text("读取宿主现有安装，不重复造一套插件管理器")).to_be_visible()
    expect(button("安装技能")).to_have_count(0)

    nav("评测中心")
    button("新建测试集").click()
    page.get_by_label("测试集名称").fill("验收问题")
    page.get_by_label("问题与期望文本").fill("审批时限|10日")
    button("保存").click()
    expect(page.get_by_role("dialog")).to_have_count(0)
    choose(page, "测试集", "验收问题")
    with page.expect_download():
        button("导出宿主评测指令").click()

    nav("接入中心")
    button("创建接入凭据").click()
    expect(page.get_by_label("执行增强")).to_be_checked()
    expect(page.get_by_label("事实核验")).to_be_checked()
    expect(page.get_by_role("dialog", name="接入凭据")).to_be_visible()
    button("关闭").click()

    nav("系统设置")
    choose(page, "主题", "深色")
    button("保存配置").click()
    expect(page.locator("html")).to_have_attribute("data-theme", "dark")
    page.reload()
    expect(page.locator("html")).to_have_attribute("data-theme", "dark")
    choose(page, "主题", "明亮")
    button("保存配置").click()
    expect(page.locator("html")).to_have_attribute("data-theme", "light")

    nav("长期记忆")
    button("删除").click()
    expect(page.get_by_role("dialog", name="确认删除")).to_be_visible()
    button("取消").click()
    nav("总览")
    button("折叠或展开导航").click()
    expect(page.locator(".app")).to_have_class(__import__("re").compile("collapsed"))
    button("折叠或展开导航").click()


def main():
    dest = ROOT / "docs" / "screenshots"
    dest.mkdir(parents=True, exist_ok=True)
    errors = []
    with tempfile.TemporaryDirectory() as tmp, sync_playwright() as pw:
        server = ThreadingHTTPServer(("127.0.0.1", 0), handler(Database(tmp)))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        browser = pw.chromium.launch(
            executable_path=os.environ.get("CHROMIUM"), args=["--no-sandbox"]
        )
        try:
            page = browser.new_page(viewport={"width": 1440, "height": 900})
            page.set_default_timeout(5000)
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.on(
                "console",
                lambda m: errors.append(m.text) if m.type == "error" else None,
            )
            page.goto(f"http://127.0.0.1:{server.server_port}")
            exercise(page)
            page.get_by_role("status").wait_for(state="hidden", timeout=8000)
            results = []
            for width, height in [(1920, 1080), (1440, 900), (1366, 768), (1024, 768)]:
                page.set_viewport_size({"width": width, "height": height})
                for key, name in PAGES.items():
                    page.get_by_role("link", name=name, exact=True).click()
                    expect(page.locator("h1")).to_have_text(
                        "工作空间总览" if key == "overview" else name
                    )
                    assert page.evaluate(
                        "document.documentElement.scrollWidth<=window.innerWidth"
                    ), (width, height, name)
                    if width == 1440:
                        page.screenshot(
                            path=str(dest / (key + ".jpg")), type="jpeg", quality=74
                        )
                    if key == "overview":
                        page.get_by_role("button", name="准备上下文", exact=True).click()
                        bounds = page.get_by_role("dialog").bounding_box()
                        assert (
                            bounds
                            and bounds["x"] >= 0
                            and bounds["y"] >= 0
                            and bounds["x"] + bounds["width"] <= width + 1
                            and bounds["y"] + bounds["height"] <= height + 1
                        )
                        page.keyboard.press("Escape")
                    results.append([width, height, key])
            assert not errors, errors
            print(
                json.dumps(
                    {
                        "pageViewportChecks": len(results),
                        "applicationErrors": errors,
                        "screenshots": len(PAGES),
                    },
                    ensure_ascii=False,
                )
            )
        finally:
            browser.close()
            server.shutdown()
            server.server_close()


if __name__ == "__main__":
    main()
