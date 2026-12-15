import hashlib
import json
import re
from pathlib import Path

from playwright.sync_api import sync_playwright

out = Path("reports/frontend-product-upgrade")
meta = json.loads((out / "environment.json").read_text("utf-8"))
url = f"http://127.0.0.1:{meta['port']}/console/"
session = meta["session"]
assert meta["database"].startswith("workbench_frontend_"), "请使用隔离验收库"
assert (Path(meta["runtime"]) / "acceptance-api.log").is_file(), "请核对隔离运行目录"
with sync_playwright() as pw:
    browser = pw.chromium.launch(channel="msedge", headless=True)
    page = browser.new_page(viewport={"width": 1440, "height": 900}, locale="zh-CN")
    page.set_default_timeout(10000)
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))

    def shot(name):
        page.screenshot(path=out / "screenshots" / f"{name}.png", animations="disabled")

    def button(name):
        return page.get_by_role("button", name=name, exact=True)

    logs = []
    page.on("console", lambda msg: logs.append(msg.text) if msg.type == "error" else None)
    page.goto(url)
    page.get_by_role("heading", name="研究工作台").wait_for()
    page.get_by_role("button", name=re.compile("SRC 本地合成")).first.wait_for()
    shot("after-home")
    button("收起指南").click()
    page.reload()
    button("打开指南").click()
    page.get_by_text("高级诊断", exact=True).click()
    button("图谱").click()
    page.get_by_text("信息关系图", exact=True).first.wait_for()
    button("设置").click()
    page.get_by_text("身份、范围与设置", exact=True).wait_for()
    button("工作台").click()
    button("查看研究成果").click()
    search = page.get_by_label("搜索任务", exact=True)
    search.fill("不存在的任务_xyz")
    page.get_by_text("没有匹配的任务，请调整搜索词。").wait_for()
    search.fill("SRC")
    row = page.locator(".results-directory button").first
    row.wait_for()
    shot("after-index")
    row.click()
    page.locator(".result-group article").first.wait_for()
    page.get_by_text("份关联证据", exact=False).first.wait_for()
    assert (
        page.get_by_text("待验证", exact=True).count()
        and page.get_by_text("已验证", exact=True).count()
    )
    shot("after-results")
    button("查看发现").first.click()
    dlg = page.get_by_role("dialog")
    dlg.get_by_role("heading", name="验证依据").wait_for()
    assert not dlg.get_by_text("执行尝试", exact=True).first.is_visible()
    dlg.get_by_text("查看协作来源技术详情").click()
    assert dlg.get_by_text("执行尝试", exact=True).first.is_visible()
    dlg.get_by_text("查看协作来源技术详情").click()
    shot("after-finding")
    dlg.get_by_role("button", name=re.compile("^查看证据")).first.click()
    dlg.locator(".artifact-pre").wait_for()
    assert dlg.locator(".artifact-pre").inner_text().strip()
    button("返回发现").click()
    dlg.get_by_role("heading", name="验证依据").wait_for()
    page.keyboard.press("Escape")
    button("证据与文件").click()
    page.get_by_role("button", name="预览证据 1").click()
    dlg.locator(".artifact-pre").wait_for()
    page.keyboard.press("Escape")
    button("补充材料").click()
    page.get_by_text("最终答复", exact=True).click()
    button("预览归档答复").wait_for()
    button("报告版本").click()
    versions = page.locator(".report-version")
    versions.first.wait_for()
    prev = versions.count()
    first_version = int(versions.first.locator("h3").inner_text().split("v")[1])
    old_response = page.request.get(
        url.replace(
            "/console/", f"/api/sessions/{session}/reports/{first_version}/export?format=markdown"
        )
    )
    assert old_response.ok
    old = old_response.body()
    button("生成报告").click()
    new_version = first_version + 1
    page.get_by_role("heading", name=f"报告 v{new_version}", exact=True).wait_for()
    assert versions.count() == prev + 1
    assert versions.nth(1).get_by_text("历史版本").count()
    shot("after-versions")
    versions.first.get_by_role("button", name="预览").click()
    dlg.locator(".report-reader .md-body").wait_for()
    chapters = dlg.get_by_label("跳至章节")
    chapters.select_option(label="已确认发现")
    assert dlg.get_by_role("heading", name="已确认发现", exact=True).evaluate(
        "(el)=>el===document.activeElement"
    )
    shot("after-report")
    dlg.get_by_role("button", name="关闭").last.focus()
    page.keyboard.press("Tab")
    assert dlg.get_by_role("button", name="关闭").first.evaluate("(e)=>e===document.activeElement")
    downloads = {}
    for label, fmt in [("Markdown", "markdown"), ("HTML", "html")]:
        with page.expect_download() as event:
            dlg.get_by_role("link", name="导出 " + label).click()
        download = event.value
        data = Path(download.path()).read_bytes()
        res = page.request.get(
            url.replace(
                "/console/", f"/api/sessions/{session}/reports/{new_version}/export?format={fmt}"
            )
        )
        assert res.ok and res.body() == data and len(data) > 100
        downloads[label] = {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
    page.keyboard.press("Escape")
    assert old == page.request.get(old_response.url).body()
    hist = versions.nth(1)
    read_url = f"**/api/sessions/{session}/reports/{first_version}"
    page.route(
        read_url,
        lambda route: route.fulfill(status=503, content_type="application/json", body="{}"),
    )
    hist.get_by_role("button", name="预览").click()
    dlg.get_by_role("alert").wait_for()
    page.unroute(read_url)
    dlg.get_by_role("button", name="重新读取").click()
    dlg.locator(".report-reader").wait_for()
    page.keyboard.press("Escape")
    button("漏洞发现").click()
    page.emulate_media(color_scheme="dark", reduced_motion="reduce")
    shot("after-dark")
    button("查看发现").first.click()
    dlg.get_by_role("heading", name="验证依据").wait_for()
    shot("after-detail-dark")
    page.keyboard.press("Escape")
    page.set_viewport_size({"width": 390, "height": 844})
    page.reload()
    button("成果").click()
    button("查看发现").first.wait_for()
    assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
    assert page.locator(".results-sheet").evaluate("e=>e.scrollWidth<=e.clientWidth+1")
    page.get_by_text("份关联证据", exact=False).first.wait_for()
    shot("after-narrow")
    button("展开侧栏").click()
    button("研究成果").click()
    search.wait_for()
    assert page.locator(".rx-sidebar").get_attribute("inert") is not None
    assert not errors, errors
    record = {
        "browser": browser.version,
        "viewport": [1440, 900],
        "narrow": [390, 844],
        "versions_before": prev,
        "new_version": new_version,
        "historical_preserved": True,
        "downloads": downloads,
        "page_errors": errors,
        "console_errors": logs,
    }
    (out / "browser-acceptance.json").write_text(
        json.dumps(record, ensure_ascii=False, indent=2) + "\n", "utf-8"
    )
    print(json.dumps(record, ensure_ascii=False))
    browser.close()
