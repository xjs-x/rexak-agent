"""Offline rendering. Run after archive.mjs in a temporary directory."""
import json
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

dest = Path(sys.argv[1])
label = sys.argv[2]
assert label in {"before", "after"}
errors = []
with sync_playwright() as pw:
    shell = next((Path.home() / "AppData/Local/ms-playwright").glob(
        "chromium_headless_shell-*/**/chrome-headless-shell.exe"
    ))
    browser = pw.chromium.launch(headless=True, executable_path=str(shell))
    page = browser.new_page(viewport={"width": 1280, "height": 820}, offline=True,
                            locale="zh-CN", timezone_id="Asia/Shanghai")
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.set_content('<!doctype html><html lang="zh-CN"><body><div class="rx-root task-layout" '
                     'style="display:flex;flex-direction:column;background:#f6f7f7" id="root">'
                     '</div></body></html>')
    page.add_style_tag(path="bundle/archive.css")
    page.add_script_tag(path="bundle/archive.js")
    page.get_by_text("读取更早的发现", exact=True).click()
    page.wait_for_selector("#task-result-r100")

    def state():
        return page.evaluate("""()=>({
          n:document.querySelectorAll('.result-group article').length,
          tail:document.querySelector('#task-result-r100 .result-state')?.textContent,
          hasBoundary:!!document.querySelector('#task-result-r99'),
          hasNew:!!document.querySelector('#task-result-new'),calls:window.calls
        })""")

    data = {"browser": browser.version, "loaded": state()}
    page.evaluate("window.change()")
    page.wait_for_selector("#task-result-new", timeout=14000)
    data["updated"] = state()
    page.wait_for_timeout(8500)
    data["unchanged"] = state()
    for width in (1280, 390):
        page.set_viewport_size({"width": width, "height": 820})
        page.get_by_role("button", name="漏洞发现", exact=True).click()
        page.screenshot(path=dest / f"{label}-{width}.png")
        page.get_by_role("button", name="报告版本", exact=True).click()
        page.screenshot(path=dest / f"{label}-versions-{width}.png")
        data[f"overflow_{width}"] = page.evaluate("""()=>[...document.querySelectorAll(
          '.task-scroll,.results-sheet,.results-sections,.report-version'
        )].some(x=>x.scrollWidth>x.clientWidth+1)""")
    data["errors"] = errors
    print(data)
    (dest / f"{label}.json").write_text(json.dumps(data, ensure_ascii=False, indent=2),
                                       encoding="utf8")
    browser.close()
    assert not errors
    if label == "after":
        assert data["updated"]["n"] == 102 and data["updated"]["hasBoundary"]
        assert data["updated"]["tail"] == "待验证"
        assert not data["overflow_1280"] and not data["overflow_390"]
