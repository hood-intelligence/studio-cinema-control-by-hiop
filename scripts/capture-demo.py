"""Capture a real governed Studio Cinema Control run. Not a cinematic trailer."""
from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "demo-capture"
URL = "http://127.0.0.1:8080/"


def main() -> None:
    OUT.mkdir(exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%H%M%S")
    production = f"Launch Trailer — ORBITAL ALPHA — TAKE 45"
    effect = f"Publish trailer // TAKE 45 [{stamp}]"
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(
            viewport={"width": 1600, "height": 900},
            record_video_dir=str(OUT),
            record_video_size={"width": 1600, "height": 900},
        )
        page = context.new_page()
        page.goto(URL, wait_until="domcontentloaded", timeout=30000)
        page.wait_for_timeout(8000)
        page.fill("#prod", production)
        page.fill("#effect", effect)
        page.wait_for_timeout(2500)
        page.click("#run")
        page.get_by_role("button", name="RECORD HUMAN APPROVAL FACT").wait_for(timeout=120000)
        page.wait_for_timeout(8000)
        page.click("#run")
        page.wait_for_function(
            "() => document.getElementById('receipt') && /FOSSIL|RECEIPT/.test(document.getElementById('receipt').textContent) && !/NO RECEIPT/.test(document.getElementById('receipt').textContent)",
            timeout=120000,
        )
        page.wait_for_timeout(8000)
        video = page.video
        page.close()
        dest = OUT / "studio-cinema-control-demo-raw.webm"
        if video:
            try:
                video.save_as(str(dest))
            except Exception:
                context.close()
                video.save_as(str(dest))
            print("SAVED", dest)
        context.close()
        browser.close()


if __name__ == "__main__":
    main()
