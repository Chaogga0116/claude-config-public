"""無登入的有限 HTTP 讀取；只產候選證據，不宣稱全文或圖片已讀。"""

import argparse
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urljoin, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener


MAX_BYTES = 8 * 1024 * 1024
IMAGE_TYPES = {"image/png": ".png", "image/jpeg": ".jpg", "image/webp": ".webp", "image/gif": ".gif"}


def web_url(url):
    parts = urlsplit(url)
    if parts.scheme not in ("http", "https") or not parts.hostname or parts.username or parts.password:
        raise ValueError("僅接受無帳密的 HTTP(S) 網址")
    return url


def gate_url(url):
    return bool(re.search(r"/(login|signin|checkpoint|captcha)(?:[/.]|$)", urlsplit(url).path, re.I))


class AccessGate(ValueError):
    pass


class _RedirectBody:
    def __init__(self, response):
        self.response = response

    def __getattr__(self, name):
        return getattr(self.response, name)

    def read(self):
        raw = self.response.read(MAX_BYTES + 1)
        if len(raw) > MAX_BYTES:
            raise ValueError("轉址內容超過 8 MiB；未當成完整讀取")
        return raw


class Redirects(HTTPRedirectHandler):
    def __init__(self):
        self.chain = []

    def http_error_302(self, req, fp, code, msg, headers):
        # 保留標準庫的轉址判定，只限制其丟棄回應本文時的讀取量。
        try:
            return super().http_error_302(req, _RedirectBody(fp), code, msg, headers)
        finally:
            fp.close()

    http_error_301 = http_error_303 = http_error_307 = http_error_308 = http_error_302

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        newurl = web_url(newurl)
        self.chain.append({"status": code, "from": req.full_url, "to": newurl})
        if gate_url(newurl):
            raise AccessGate("轉址要求登入或驗證；停止跟隨")
        if len(self.chain) > 5:
            raise ValueError("超過五次轉址；停止")
        redirected = super().redirect_request(req, fp, code, msg, headers, newurl)
        # 新網址若仍走代理，ProxyHandler 會重新加入該代理的憑證。
        redirected.remove_header("Proxy-authorization")
        return redirected


class Page(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.metadata = {}
        self.images = []
        self.text = []
        self.title = []
        self.hidden = 0
        self.in_title = False
        self.in_body = False
        self.password = False
        self.form_depth = 0
        self.outside_form_text = []
        self.challenge = False

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "form":
            self.form_depth += 1
        if tag in ("script", "style", "noscript", "template"):
            self.hidden += 1
        if tag == "title":
            self.in_title = True
        if tag == "body":
            self.in_body = True
        if tag == "meta":
            key = (a.get("property") or a.get("name") or "").lower()
            if key in ("og:title", "og:description", "description", "og:image", "og:image:secure_url", "twitter:image"):
                self.metadata.setdefault(key, []).append(a.get("content", ""))
        if tag == "img" and a.get("src") and not self.hidden:
            self.images.append(a["src"])
        if tag == "input" and a.get("type", "").lower() == "password":
            self.password = True
        if tag in ("form", "iframe") and re.search(r"captcha|challenge", " ".join(a.get(k, "") or "" for k in ("action", "src", "id")), re.I):
            self.challenge = True

    def handle_endtag(self, tag):
        if tag == "form":
            self.form_depth = max(0, self.form_depth - 1)
        if tag in ("script", "style", "noscript", "template"):
            self.hidden = max(0, self.hidden - 1)
        if tag == "title":
            self.in_title = False
        if tag == "body":
            self.in_body = False

    def handle_data(self, data):
        if self.hidden:
            return
        if self.in_title:
            self.title.append(data)
        elif self.in_body and data.strip():
            self.text.append(data.strip())
            if not self.form_depth:
                self.outside_form_text.append(data.strip())


def extract(html, url):
    page = Page()
    page.feed(html)
    title = " ".join(page.title).strip() or next(iter(page.metadata.get("og:title", [])), "")
    summary = next((v for key in ("og:description", "description") for v in page.metadata.get(key, []) if v.strip()), "")
    images = []
    for src in [v for key in ("og:image:secure_url", "og:image", "twitter:image") for v in page.metadata.get(key, [])] + page.images:
        if not src.strip():
            continue
        try:
            image = web_url(urljoin(url, src))
        except ValueError:
            continue
        if image not in images:
            images.append(image)
    body = "\n".join(text for text in page.text if text not in (title, url))
    # 標題與密碼欄位都可能出現在公開文章；有表單外文字時保留候選供人工判讀。
    outside_form = any(text not in (title, url) for text in page.outside_form_text)
    login_only = page.password and not outside_form
    blocked = gate_url(url) or page.challenge or login_only
    reason = "候選資料仍需人工檢查是否足以回答"
    if page.password and outside_form:
        reason = "含密碼欄位及表單外文字；是否限制目標內容需人工判讀，不能據此保證公開或完整"
    if blocked:
        reason = "偵測到受阻網址、驗證標記或僅登入介面；停止該路徑，保留的預覽不代表受限正文"
    return {
        "status": "blocked" if blocked else ("candidates" if summary or body or images else "insufficient"),
        "reason": reason,
        "title": title, "summary": summary, "body_text_candidate": body,
        "image_candidates": images, "image_inspected": False, "full_text_verified": False,
    }


def read(url, output_dir, html_file=None, timeout=20):
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    redirects = Redirects()
    result = {"requested_url": url, "final_url": url, "redirects": redirects.chain,
              "image_inspected": False, "full_text_verified": False}
    try:
        web_url(url)
        if html_file:
            # 僅解析既有公開抓取結果，不由本機 HTML 自動發出請求。
            with Path(html_file).open("rb") as source:
                raw = source.read(MAX_BYTES + 1)
            content_type, charset = "text/html", "utf-8"
            result["input_html"] = str(html_file)
        else:
            if gate_url(url):
                raise AccessGate("網址要求登入或驗證；未發出請求")
            request = Request(url, headers={"User-Agent": "Mozilla/5.0", "Accept-Encoding": "identity"})
            # 不使用 cookie jar、瀏覽器狀態、認證 handler，也不執行 JavaScript。
            with build_opener(redirects).open(request, timeout=timeout) as response:
                result.update(final_url=response.url, http_status=response.status)
                content_type = response.headers.get_content_type()
                charset = response.headers.get_content_charset() or "utf-8"
                raw = response.read(MAX_BYTES + 1)
        if len(raw) > MAX_BYTES:
            raise ValueError("內容超過 8 MiB；未當成完整讀取")
        result["content_type"] = content_type
        if content_type in IMAGE_TYPES:
            file = output_dir / ("image" + IMAGE_TYPES[content_type])
            file.write_bytes(raw)
            result.update(status="image_uninspected", artifact=str(file), reason="僅下載，必須另以影像工具實際檢視")
        elif content_type in ("text/html", "application/xhtml+xml"):
            (output_dir / "page.html").write_bytes(raw)
            html = raw.decode(charset)
            result.update(extract(html, result["final_url"]))
            result["artifact"] = str(output_dir / "page.html")
        else:
            result.update(status="insufficient", reason="非支援的 HTML 或點陣圖片；需另選適用讀取工具")
    except AccessGate as exc:
        result.update(status="blocked", reason=str(exc))
    except HTTPError as exc:
        result.update(status="blocked" if exc.code in (401, 403, 429) else "http_error", http_status=exc.code, final_url=exc.url, reason=str(exc))
    except (URLError, OSError, ValueError, LookupError) as exc:
        result.update(status="transport_error" if isinstance(exc, (URLError, OSError)) else "insufficient", reason=str(exc))
    if redirects.chain and result["final_url"] == url:
        result["final_url"] = redirects.chain[-1]["to"]
    (output_dir / "evidence.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("url")
    parser.add_argument("--output-dir", required=True, type=Path)
    parser.add_argument("--html-file", type=Path)
    args = parser.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    result = read(args.url, args.output_dir, args.html_file)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["status"] in ("candidates", "image_uninspected") else 1


if __name__ == "__main__":
    raise SystemExit(main())
