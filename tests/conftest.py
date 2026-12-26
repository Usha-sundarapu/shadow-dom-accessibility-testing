import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

import pytest
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
TESTBED = ROOT / "testbed"
SRC = ROOT / "src"


def find_free_port():
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


@pytest.fixture(scope="session")
def server_port():
    port = find_free_port()
    proc = subprocess.Popen(
        [sys.executable, "-m", "http.server", str(port), "-b", "127.0.0.1"],
        cwd=str(TESTBED),
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    url = f"http://127.0.0.1:{port}/index.html"
    deadline = time.time() + 20
    last_err = None
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=2) as resp:
                if resp.status == 200:
                    break
        except Exception as exc:
            last_err = exc
        time.sleep(0.25)
    else:
        proc.terminate()
        raise RuntimeError(f"testbed server did not become ready: {last_err}")
    yield port
    proc.terminate()
    try:
        proc.wait(timeout=5)
    except Exception:
        proc.kill()


@pytest.fixture(scope="session")
def browser():
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        yield browser
        browser.close()


@pytest.fixture
def page(browser, server_port):
    context = browser.new_context()
    pg = context.new_page()
    pg.goto(f"http://127.0.0.1:{server_port}/index.html", wait_until="networkidle")
    yield pg
    context.close()


@pytest.fixture
def inject_locator(page):
    """Load diagnostics.js + shadow_pathfinder.js + accessibility_locator.js into the page."""
    js = ""
    for name in ["diagnostics.js", "shadow_pathfinder.js", "accessibility_locator.js"]:
        js += (SRC / name).read_text(encoding="utf-8") + "\n"
    page.add_script_tag(content=js)

