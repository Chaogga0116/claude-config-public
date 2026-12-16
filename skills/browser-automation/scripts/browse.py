#!/usr/bin/env python3
"""
browse.py — 用 Playwright headless Chromium 瀏覽網頁

用法：
  # 取網頁純文字
  python3 browse.py --url "https://example.com" --mode text

  # 取完整 HTML（截取 body）
  python3 browse.py --url "https://example.com" --mode html

  # 截圖存檔
  python3 browse.py --url "https://example.com" --mode screenshot --out /tmp/shot.png

  # 等待特定 selector 出現再擷取
  python3 browse.py --url "https://example.com" --wait "#content" --mode text

  # 執行 JavaScript 並回傳結果
  python3 browse.py --url "https://example.com" --js "document.title"
"""
import argparse
import sys
from pathlib import Path

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", required=True)
    ap.add_argument("--mode", choices=["text", "html", "screenshot"], default="text")
    ap.add_argument("--wait", default="", help="等待此 CSS selector 出現（最多 10s）")
    ap.add_argument("--js", default="", help="執行 JS 並輸出結果（優先於 --mode）")
    ap.add_argument("--out", default="", help="screenshot 存檔路徑（預設 /tmp/screenshot.png）")
    ap.add_argument("--timeout", type=int, default=15000, help="頁面載入逾時 ms（預設 15000）")
    args = ap.parse_args()

    try:
        from playwright.sync_api import sync_playwright, TimeoutError as PWTimeout
    except ImportError:
        print("缺少套件，請執行：pip install playwright && playwright install chromium", file=sys.stderr)
        sys.exit(2)

    with sync_playwright() as p:
        browser = p.chromium.launch(
            headless=True,
            args=["--no-sandbox", "--disable-dev-shm-usage"],
        )
        page = browser.new_page(
            user_agent="Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/120 Safari/537.36"
        )
        try:
            page.goto(args.url, wait_until="domcontentloaded", timeout=args.timeout)
            if args.wait:
                page.wait_for_selector(args.wait, timeout=args.timeout)
        except PWTimeout:
            print(f"逾時：{args.url} 在 {args.timeout}ms 內未完成載入", file=sys.stderr)
            browser.close()
            sys.exit(1)

        if args.js:
            result = page.evaluate(args.js)
            print(result)
        elif args.mode == "screenshot":
            out = args.out or "/tmp/screenshot.png"
            page.screenshot(path=out, full_page=True)
            print(f"截圖已存至：{out}")
        elif args.mode == "html":
            print(page.inner_html("body"))
        else:  # text
            # 移除 script/style 後取 innerText
            text = page.evaluate("""() => {
                document.querySelectorAll('script,style,nav,footer,header,[role="banner"],[role="navigation"]')
                    .forEach(el => el.remove())
                return document.body.innerText
            }""")
            # 壓縮多餘空行
            import re
            text = re.sub(r'\n{3,}', '\n\n', text.strip())
            print(text)

        browser.close()

if __name__ == "__main__":
    main()
