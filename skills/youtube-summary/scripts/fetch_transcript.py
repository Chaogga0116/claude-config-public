#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
fetch_transcript.py — 取得 YouTube 影片的元資料與字幕

字幕一律走 yt-dlp（用 `python -m yt_dlp` 呼叫以避開 PATH 問題）。
yt-dlp 缺席或失敗時 fallback 到 InnerTube／watch page 直連，但**只拿得到元資料**：
YouTube 現行反爬會對沒帶 pot token 的 timedtext 請求回傳空 body，純 urllib 無解。
所以要字幕就必須先 `python -m pip install -U yt-dlp`。

用法：
  python fetch_transcript.py <URL 或 video_id>              # 輸出 JSON（元資料 + 字幕）
  python fetch_transcript.py <URL> --text-only              # 只輸出字幕純文字
  python fetch_transcript.py <URL> --meta-only              # 只輸出元資料（快，不抓字幕）
  python fetch_transcript.py <URL> --lang=zh-Hant,zh,en     # 指定語言優先序
  python fetch_transcript.py <URL> --cookies-from=chrome    # 需登入的影片才加

離開碼：0 成功；1 元資料與字幕都拿不到；2 有元資料但影片沒有任何字幕軌；3 有字幕軌但下載或解析失敗；4 缺 yt-dlp 導致拿不到字幕；5 有字幕軌但沒有符合要求的語言。
"""
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.request

DEFAULT_LANGS = ["zh-Hant", "zh-TW", "zh-Hans", "zh", "en"]

# Windows 主控台預設 CP950，中文字幕會炸 UnicodeEncodeError，強制 UTF-8
for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass


def log(msg):
    print(msg, file=sys.stderr)


def extract_video_id(url_or_id):
    patterns = [
        r"(?:v=|youtu\.be/|shorts/|embed/|live/)([A-Za-z0-9_-]{11})",
        r"^([A-Za-z0-9_-]{11})$",
    ]
    for p in patterns:
        m = re.search(p, url_or_id)
        if m:
            return m.group(1)
    raise ValueError("無法從輸入解析 video_id：%s" % url_or_id)


# --------------------------------------------------------------------------
# VTT 解析
# --------------------------------------------------------------------------

def _vtt_time_to_sec(t):
    """00:01:23.456 → 83.456"""
    parts = t.strip().replace(",", ".").split(":")
    try:
        if len(parts) == 3:
            return float(parts[0]) * 3600 + float(parts[1]) * 60 + float(parts[2])
        if len(parts) == 2:
            return float(parts[0]) * 60 + float(parts[1])
        return float(parts[0])
    except ValueError:
        return 0.0


def parse_vtt(vtt):
    """解析 WebVTT 成 segments，並去掉自動字幕特有的整行重複。"""
    segments = []
    lines = vtt.splitlines()
    i = 0
    while i < len(lines):
        if "-->" not in lines[i]:
            i += 1
            continue
        times = lines[i].split("-->")
        start = _vtt_time_to_sec(times[0])
        end = _vtt_time_to_sec(times[1].strip().split()[0])
        i += 1
        text_lines = []
        while i < len(lines) and lines[i].strip():
            clean = re.sub(r"<[^>]+>", "", lines[i]).strip()  # 去掉逐字計時標籤
            if clean:
                text_lines.append(clean)
            i += 1
        if text_lines:
            segments.append({
                "text": " ".join(text_lines),
                "start": round(start, 2),
                "duration": round(end - start, 2),
            })
    return _dedup(segments)


def _dedup(segments):
    """自動字幕的捲動效果會讓同一句連續出現數次，只留下第一次。"""
    out = []
    for seg in segments:
        if out and out[-1]["text"] == seg["text"]:
            out[-1]["duration"] = round(
                seg["start"] + seg["duration"] - out[-1]["start"], 2
            )
            continue
        out.append(seg)
    return out


# --------------------------------------------------------------------------
# 方法一：yt-dlp
# --------------------------------------------------------------------------

def _ytdlp_cmd():
    """回傳可用的 yt-dlp 呼叫方式；優先用 python -m，因為 Scripts/ 常不在 PATH。"""
    try:
        subprocess.run(
            [sys.executable, "-m", "yt_dlp", "--version"],
            capture_output=True, timeout=30, check=True,
        )
        return [sys.executable, "-m", "yt_dlp"]
    except Exception:
        pass
    exe = shutil.which("yt-dlp")
    if exe:
        return [exe]
    return None


def _run(cmd, timeout=120):
    return subprocess.run(
        cmd, capture_output=True, timeout=timeout,
        encoding="utf-8", errors="replace",
    )


def ytdlp_meta(base, video_id, cookies_from):
    """用 --dump-json 取元資料，同時取得可用字幕語言清單。"""
    cmd = base + ["--dump-json", "--skip-download", "--no-warnings"]
    if cookies_from:
        cmd += ["--cookies-from-browser", cookies_from]
    cmd.append("https://www.youtube.com/watch?v=%s" % video_id)

    r = _run(cmd)
    if r.returncode != 0 or not r.stdout.strip():
        raise RuntimeError((r.stderr or "yt-dlp 無輸出").strip()[-300:])

    d = json.loads(r.stdout.splitlines()[0])
    langs = sorted(set(list(d.get("subtitles") or {}) + list(d.get("automatic_captions") or {})))
    return {
        "video_id": video_id,
        "title": d.get("title"),
        "channel": d.get("uploader") or d.get("channel"),
        "duration": d.get("duration"),
        "upload_date": d.get("upload_date"),
        "description": d.get("description"),
        "chapters": [
            {"start": c.get("start_time"), "title": c.get("title")}
            for c in (d.get("chapters") or [])
        ],
        "available_subtitle_langs": langs,
        "has_manual_subs": bool(d.get("subtitles")),
    }


def _pick_lang_patterns(preferred, available):
    """
    自動字幕的語言碼是複合式的（例：繁中翻譯軌叫 zh-Hant-zh-Hans），
    所以照優先序轉成前綴比對，比對得到才丟給 yt-dlp，避免下載一堆用不到的語言。
    """
    picks = []
    for want in preferred:
        for code in available:
            if code == want or code.startswith(want + "-"):
                picks.append(code)
        if picks:
            return picks
    # 優先序全都沒中，退一步只看主語言（zh-Hant → zh）
    for want in preferred:
        prefix = want.split("-")[0]
        for code in available:
            if code.startswith(prefix):
                picks.append(code)
        if picks:
            return picks
    return []


class NoMatchingLang(RuntimeError):
    """有字幕軌但沒有符合要求的語言；與下載失敗分開，離開碼才區分得出來。"""


def ytdlp_captions(base, video_id, langs, available, cookies_from):
    """下載字幕檔並解析；回傳 (lang_code, segments)。"""
    picks = _pick_lang_patterns(langs, available)
    if not picks:
        raise NoMatchingLang("影片沒有符合 %s 的字幕（可用：%s）" % (langs, available[:10]))

    tmpdir = tempfile.mkdtemp(prefix="ytsub_")
    try:
        for code in picks[:3]:  # 只試前三個，避免退化成逐一嘗試上百種翻譯軌
            cmd = base + [
                "--write-subs", "--write-auto-subs",
                "--sub-format", "vtt",
                "--sub-langs", code,
                "--skip-download", "--no-warnings",
                "-o", os.path.join(tmpdir, "%(id)s"),
                "https://www.youtube.com/watch?v=%s" % video_id,
            ]
            if cookies_from:
                cmd += ["--cookies-from-browser", cookies_from]

            r = _run(cmd, timeout=180)
            files = glob.glob(os.path.join(tmpdir, "*.vtt"))
            if not files:
                log("[yt-dlp] %s 無字幕檔：%s" % (code, (r.stderr or "").strip()[-160:]))
                continue

            with open(files[0], encoding="utf-8", errors="replace") as f:
                segments = parse_vtt(f.read())
            if segments:
                return code, segments
            for f_ in files:
                os.remove(f_)
        raise RuntimeError("yt-dlp 取得字幕檔但解析後為空")
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)


# --------------------------------------------------------------------------
# 方法二：InnerTube / watch page 直連（無套件相依的 fallback）
# --------------------------------------------------------------------------

UA_WEB = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
          "(KHTML, like Gecko) Chrome/127.0.0.0 Safari/537.36")


def _http(url, data=None, ua=UA_WEB, timeout=25):
    headers = {"User-Agent": ua, "Accept-Language": "zh-TW,zh;q=0.9,en;q=0.8"}
    if data is not None:
        headers["Content-Type"] = "application/json"
        data = json.dumps(data).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers=headers)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", "replace")


def _player_response(video_id):
    """從 watch page 內嵌資料取得播放器回應；不使用硬編碼 API 憑證。"""
    try:
        html = _http("https://www.youtube.com/watch?v=%s&hl=zh-TW" % video_id)
        m = re.search(
            r"ytInitialPlayerResponse\s*=\s*(\{.+?\})\s*;\s*(?:var|</script>)",
            html,
            re.S,
        )
        if m:
            return json.loads(m.group(1))
    except Exception as e:
        log("[fallback] watch page 失敗：%s" % str(e)[:120])
    return None


def fallback_fetch(video_id, langs):
    """回傳 (meta, lang_code_or_None, segments)。字幕拿不到時前兩者仍可能有值。"""
    pr = _player_response(video_id)
    if not pr:
        return None, None, []

    det = pr.get("videoDetails") or {}
    if not det.get("title"):
        # 影片不存在／已下架／需登入時 videoDetails 會整包缺席，別回傳一包 null 假裝成功
        ps = pr.get("playabilityStatus") or {}
        log("[fallback] 取不到影片資訊：%s" % (ps.get("reason") or ps.get("status") or "未知原因"))
        return None, None, []

    meta = {
        "video_id": video_id,
        "title": det.get("title"),
        "channel": det.get("author"),
        "duration": int(det.get("lengthSeconds") or 0) or None,
        "upload_date": None,
        "description": det.get("shortDescription"),
        "chapters": [],
        "available_subtitle_langs": [],
        "has_manual_subs": False,
    }

    tracks = ((pr.get("captions") or {})
              .get("playerCaptionsTracklistRenderer", {})
              .get("captionTracks", []))
    meta["available_subtitle_langs"] = [t.get("languageCode") for t in tracks]
    if not tracks:
        return meta, None, []

    chosen = None
    for want in langs:
        for t in tracks:
            code = t.get("languageCode", "")
            if code == want or code.startswith(want.split("-")[0]):
                chosen = t
                break
        if chosen:
            break
    chosen = chosen or tracks[0]

    url = chosen["baseUrl"]
    if "fmt=" not in url:
        url += "&fmt=json3"
    try:
        raw = _http(url)
    except Exception as e:
        log("[fallback] 字幕下載失敗：%s" % str(e)[:120])
        return meta, None, []

    if not raw.strip():
        # YouTube 現行反爬：timedtext 少了 pot token 就回 200 空 body，純 urllib 無解
        log("[fallback] YouTube 傳回空字幕（需 pot token），直連拿不到字幕。")
        log("           請安裝 yt-dlp：python -m pip install -U yt-dlp")
        return meta, None, []

    try:
        j = json.loads(raw)
    except Exception as e:
        log("[fallback] 字幕解析失敗：%s" % str(e)[:120])
        return meta, None, []

    segments = []
    for ev in j.get("events", []):
        text = "".join(s.get("utf8", "") for s in ev.get("segs", [])).strip()
        if text:
            segments.append({
                "text": re.sub(r"\s+", " ", text),
                "start": round((ev.get("tStartMs") or 0) / 1000, 2),
                "duration": round((ev.get("dDurationMs") or 0) / 1000, 2),
            })
    return meta, chosen.get("languageCode"), _dedup(segments)


# --------------------------------------------------------------------------
# 主流程
# --------------------------------------------------------------------------

def main():
    args = sys.argv[1:]
    if not args or args[0].startswith("--"):
        print(__doc__, file=sys.stderr)
        sys.exit(1)

    text_only = "--text-only" in args
    meta_only = "--meta-only" in args
    lang_arg = next((a for a in args if a.startswith("--lang=")), None)
    langs = lang_arg.split("=", 1)[1].split(",") if lang_arg else DEFAULT_LANGS
    ck_arg = next((a for a in args if a.startswith("--cookies-from=")), None)
    cookies_from = ck_arg.split("=", 1)[1] if ck_arg else None

    try:
        video_id = extract_video_id(args[0])
    except ValueError as e:
        print("錯誤：%s" % e, file=sys.stderr)
        sys.exit(1)

    meta, lang_code, segments = None, None, []
    meta_error = None
    caption_error = None
    lang_mismatch = None
    ytdlp_missing = False

    base = _ytdlp_cmd()
    if base:
        try:
            meta = ytdlp_meta(base, video_id, cookies_from)
            log("[元資料來源：yt-dlp] %s／%s" % (meta.get("title"), meta.get("channel")))
        except Exception as e:
            meta_error = str(e)[:300]
            log("[yt-dlp 元資料失敗] %s" % meta_error)
        if meta and not meta_only:
            try:
                lang_code, segments = ytdlp_captions(
                    base, video_id, langs, meta["available_subtitle_langs"], cookies_from
                )
                log("[字幕來源：yt-dlp／%s] %d 段" % (lang_code, len(segments)))
            except NoMatchingLang as e:
                lang_mismatch = str(e)[:300]
                log("[yt-dlp 字幕] %s" % lang_mismatch)
            except Exception as e:
                caption_error = str(e)[:300]
                log("[yt-dlp 字幕失敗] %s" % caption_error[:200])
    else:
        ytdlp_missing = True
        log("[提示] 找不到 yt-dlp，改走直連 fallback。安裝：python -m pip install -U yt-dlp")

    if meta is None or (not meta_only and not segments):
        fb_meta, fb_lang, fb_segments = fallback_fetch(video_id, langs)
        if meta is None and fb_meta:
            meta = fb_meta
            log("[元資料來源：直連] %s／%s" % (meta.get("title"), meta.get("channel")))
        if not segments and fb_segments:
            lang_code, segments = fb_lang, fb_segments
            log("[字幕來源：直連／%s] %d 段" % (lang_code, len(segments)))

    if meta is None:
        log("錯誤：元資料與字幕都取不到。影片可能已下架、設為私人，或需要登入。")
        if meta_error:
            log("  yt-dlp 回報：%s" % meta_error)
        log("需登入時請加 --cookies-from=chrome（瀏覽器須先登入 YouTube 且完全關閉）。")
        sys.exit(1)

    if meta_only:
        print(json.dumps(meta, ensure_ascii=False, indent=2))
        sys.exit(0)

    if not segments:
        avail = meta.get("available_subtitle_langs") or []
        avail_txt = ", ".join(avail[:8]) or "未知"
        if avail and caption_error:
            log("警告：字幕下載或解析失敗，**不代表本片沒有字幕**（可用字幕軌：%s）。" % avail_txt)
            log("  失敗原因：%s" % caption_error)
            code = 3
        elif avail and lang_mismatch:
            log("警告：本片有字幕軌（%s），但沒有符合要求語言（%s）的字幕。" % (avail_txt, ", ".join(langs)))
            code = 5
        elif avail and ytdlp_missing:
            log("警告：本片有字幕軌（%s），但本機沒有 yt-dlp，純直連拿不到字幕（YouTube 對沒帶 pot token 的 timedtext 回空 body）。" % avail_txt)
            log("  安裝後重試：python -m pip install -U yt-dlp")
            code = 4
        elif caption_error:
            log("警告：列不出字幕軌而且取字幕失敗，**不代表本片沒有字幕**。")
            log("  失敗原因：%s" % caption_error)
            code = 3
        else:
            log("警告：查不到任何字幕軌，只回傳元資料；請改用標題與說明欄做摘要並向使用者說明限制。")
            code = 2
        if text_only:
            print(meta.get("description") or "")
        else:
            print(json.dumps(dict(meta, lang=None, segments=[]), ensure_ascii=False, indent=2))
        sys.exit(code)

    if text_only:
        print(" ".join(s["text"].replace("\n", " ") for s in segments))
    else:
        print(json.dumps(dict(meta, lang=lang_code, segments=segments),
                         ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
