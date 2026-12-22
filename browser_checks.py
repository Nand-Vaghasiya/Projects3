"""Run from the repository root. Each server uses a disposable local database."""

import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from urllib.request import urlopen

from playwright.sync_api import sync_playwright

OUT = Path("artifacts")
OUT.mkdir(exist_ok=True)


def verify(page, name):
    if name == "valveloom":
        page.wait_for_selector("#rows tr:nth-child(10)")
        page.wait_for_function("document.querySelector('canvas').width===1120")
        assert "Type conflict" in page.inner_text("#expected")
        page.screenshot(path=OUT / (name + ".png"), full_page=True)
        page.select_option("#kind", "Pump")
        page.fill("#reason", "Matched example register")
        page.click("#save")
        page.wait_for_selector('#rev:has-text("Rev 1")')
        assert "Matched" in page.inner_text("#expected")
        with page.expect_download() as download:
            page.click("#xlsx")
        assert download.value.path().read_bytes().startswith(b"PK")
        page.click("#filter")
        assert page.locator("#rows tr").count() == 1
        page.click("#lines")
        page.click("#new")
        png = page.request.get(page.url + "example/sample.png").body()
        page.set_input_files(
            "[name=drawing]", dict(name="test.png", mimeType="image/png", buffer=png)
        )
        page.click("#analyze")
        page.wait_for_selector('#expected:has-text("Unverified")')
    elif name == "ppe_chronicle":
        page.wait_for_selector("#events button")
        page.wait_for_function("document.querySelector('video').readyState>=2")
        page.locator("#events button").filter(has_text="No vest").click()
        page.wait_for_function("!document.querySelector('video').seeking")
        page.screenshot(path=OUT / (name + ".png"), full_page=True)
        page.click("#play")
        page.wait_for_selector('#play:has-text("Pause")')
        page.click("#play")
        page.select_option("#verdict", "False positive")
        page.fill("#note", "Illustration")
        page.click("#save")
        page.wait_for_selector('#events button:has-text("False positive")')
        page.fill("#duration", "6")
        page.click("#apply")
        page.wait_for_function(
            "!document.querySelector('#events').innerText.includes('No vest')"
        )
        with page.expect_download() as dl:
            page.click("#export")
        assert '"events"' in dl.value.path().read_text()
    else:
        page.wait_for_selector('#answer:has-text("DC-24")')
        page.screenshot(path=OUT / (name + ".png"), full_page=True)
        page.click("#response [data-cite]")
        page.wait_for_selector('#content .soft:has-text("DC-24")')
        page.click("#dialog [data-close]")
        page.click("#follow")
        assert page.input_value("#scope") == "DOC-17"
        page.fill("#q", "How long to retain the superseded revision?")
        page.click("#ask")
        page.wait_for_selector('#answer:has-text("90 days")')
        page.click("#compare")
        page.wait_for_selector('#diff:has-text("DC-11")')
        assert "DC-24" in page.inner_text("#diff")
        page.click("#dialog [data-close]")
        page.click("#add")
        page.fill("[name=code]", "PRO-40")
        page.fill("[name=title]", "Handover")
        page.select_option("[name=state]", "released")
        page.set_input_files(
            "[name=file]",
            dict(
                name="issue.txt",
                mimeType="text/plain",
                buffer=b"7.1 Delivery notes go to the Vancouver warehouse.",
            ),
        )
        page.click("#submit")
        page.wait_for_selector('#items button:has-text("PRO-40")')
        page.fill("#q", "delivery notes")
        page.click("#ask")
        page.wait_for_selector('#answer:has-text("Vancouver")')
        page.click("#recent")
        assert "delivery notes" in page.inner_text("#items")
    page.set_viewport_size({"width": 390, "height": 850})
    page.wait_for_timeout(200)
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth+1"), name


def run():
    with sync_playwright() as pw, tempfile.TemporaryDirectory() as folder:
        browser = pw.chromium.launch()
        failures = []
        for port, name in enumerate(
            ("valveloom", "ppe_chronicle", "revisionquay"), 8211
        ):
            server = subprocess.Popen(
                [
                    sys.executable,
                    "-m",
                    "uvicorn",
                    name + ".app:app",
                    "--port",
                    str(port),
                    "--log-level",
                    "warning",
                ],
                env={
                    **os.environ,
                    "WORK_HOME": folder,
                    "GENERATOR": "extract",
                    "EMBEDDINGS": "lexical",
                },
            )
            url = f"http://127.0.0.1:{port}/"
            page = browser.new_page(viewport={"width": 1390, "height": 940})
            errors = []
            page.on("pageerror", lambda e: errors.append(str(e)))
            try:
                for _ in range(160):
                    try:
                        if urlopen(url + "health", timeout=1).status == 200:
                            break
                    except OSError:
                        time.sleep(0.15)
                page.goto(url)
                verify(page, name)
                assert not errors, errors
                print(name, "passed")
            except Exception as exc:
                print(name, exc, errors, page.locator("body").inner_text()[-450:])
                failures.append(name)
            finally:
                page.close()
                server.terminate()
                server.wait(15)
        browser.close()
        assert not failures, failures


if __name__ == "__main__":
    run()
