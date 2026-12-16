#!/usr/bin/env python3
"""共用教訓庫的查詢、草稿與本機訊號工具，只使用標準庫。"""
import argparse
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
import json
import os
from pathlib import Path
import re
import secrets
import sys


SKIP = {"README.md", "INDEX.md"}
NAME = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*\Z")
FRONT = re.compile(r"\A---\s*\n(.*?)\n---(?:\n|$)", re.DOTALL)


def encoded(value):
    return json.dumps(value, ensure_ascii=False)


def timestamp(raw):
    value = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    if value.tzinfo is None:
        raise ValueError("訊號時間必須含時區")
    return value.astimezone(timezone.utc)


def read_signals(path):
    records, bad = [], 0
    if not path.exists():
        return records, bad
    for line in path.read_bytes().splitlines():
        try:
            item = json.loads(line)
            if not isinstance(item, dict) or not isinstance(item.get("id"), str):
                raise ValueError("訊號缺少代號")
            timestamp(item["ts"])
            kind = item["type"]
            if kind == "resolve":
                if (not isinstance(item["signal_ids"], list) or not item["signal_ids"]
                        or not all(isinstance(v, str) for v in item["signal_ids"])
                        or item["action"] not in {"fixed", "rejected", "merged", "noted"}):
                    raise ValueError("結案格式錯誤")
            elif kind == "report":
                if (item["report_type"] not in {"wrong", "outdated", "duplicate", "missing"}
                        or not isinstance(item["lesson"], str) or not isinstance(item["detail"], str)):
                    raise ValueError("回報格式錯誤")
            elif kind == "feedback":
                if (type(item["score"]) is not int or item["score"] not in {-1, 1}
                        or not isinstance(item["lesson"], str)):
                    raise ValueError("打分格式錯誤")
            elif kind == "miss":
                if not isinstance(item["query"], str):
                    raise ValueError("查詢格式錯誤")
            else:
                raise ValueError("未知訊號類型")
            records.append(item)
        except (ValueError, KeyError, TypeError, AttributeError):
            bad += 1
    return records, bad


def unresolved(records):
    closed = {target for record in records if record["type"] == "resolve"
              for target in record["signal_ids"]}
    return [record for record in records if record["type"] != "resolve" and record["id"] not in closed]


def pending_count(records):
    return sum(record["type"] in {"report", "miss"}
               or (record["type"] == "feedback" and record["score"] == -1)
               for record in unresolved(records))


def repo_name(cwd):
    for folder in (cwd, *cwd.parents):
        marker = folder / ".git"
        if marker.is_dir():
            return folder.name
        if marker.is_file():
            match = re.match(r"gitdir:\s*(.+)", marker.read_text(encoding="utf-8").strip())
            if match:
                gitdir = (folder / match[1]).resolve()
                if gitdir.parent.name == "worktrees" and gitdir.parent.parent.name == ".git":
                    return gitdir.parent.parent.parent.name
            return folder.name
    return cwd.name


def scope_list(raw):
    return [part.strip().strip("'\"") for part in raw.strip().strip("[]").split(",") if part.strip()]


def entries(root, drafts=False):
    directory = root / "inbox" if drafts else root
    result = []
    for path in sorted(directory.glob("*.md")):
        if path.name in SKIP or path.name.startswith(".") or not path.is_file():
            continue
        content = path.read_text(encoding="utf-8")
        match = FRONT.match(content)
        meta = {}
        if match:
            for line in match[1].splitlines():
                key, sep, value = line.partition(":")
                if sep:
                    value = value.strip()
                    if value.startswith('"'):
                        try:
                            value = json.loads(value)
                        except ValueError:
                            value = value.strip('"')
                    meta[key] = value.strip("'")
        result.append({"name": meta.get("name", path.stem), "description": meta.get("description", ""),
                       "scope": scope_list(meta.get("scope", "")), "path": str(path),
                       "unverified": drafts, "body": content[match.end():] if match else content,
                       "meta": meta})
    return result


def public(entry):
    return {key: value for key, value in entry.items() if key not in {"body", "meta"}}


def search(root, keywords, scope=None, require_all=True):
    results = []
    for entry in entries(root) + entries(root, drafts=True):
        if scope and not ({scope.casefold(), "all"} & {s.casefold() for s in entry["scope"]}):
            continue
        scores = [sum(weight for key, weight in (("description", 3), ("name", 2), ("body", 1))
                      if term.casefold() in entry[key].casefold()) for term in keywords]
        if (all(scores) if require_all else any(scores)):
            results.append({**public(entry), "score": sum(scores)})
    return sorted(results, key=lambda item: (-item["score"], item["unverified"], item["path"]))


def signal(kind, **fields):
    now = datetime.now(timezone.utc)
    return {"id": f"sig-{now.strftime('%Y%m%dT%H%M%S%fZ')}-{secrets.token_hex(2)}",
            "type": kind, "ts": now.isoformat(), "repo": repo_name(Path.cwd()), **fields}


class WriteFailure(Exception):
    def __init__(self, payload, error):
        self.payload = {**payload, "error": f"寫入失敗：{error}"}


def append_json_line(path, record):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a+b") as stream:
        stream.seek(0, os.SEEK_END)
        prefix = b""
        if stream.tell():
            stream.seek(-1, os.SEEK_END)
            if stream.read(1) != b"\n":
                prefix = b"\n"
        stream.write(prefix + (encoded(record) + "\n").encode("utf-8"))


def append_signal(root, record):
    try:
        append_json_line(root / "inbox" / "signals.jsonl", record)
    except OSError as exc:
        raise WriteFailure(record, exc) from exc


def require_lesson(root, name):
    if not NAME.fullmatch(name) or not any(item["name"] == name for item in entries(root)):
        raise ValueError(f"教訓不存在：{name}")


def page(items, limit):
    return {"items": items[:limit], "total": len(items), "has_more": len(items) > limit}


def triage(root, days, limit):
    records, bad = read_signals(root / "inbox" / "signals.jsonl")
    pending = unresolved(records)
    since = datetime.now(timezone.utc) - timedelta(days=days)
    feedback, misses = defaultdict(list), {}
    for record in pending:
        if timestamp(record["ts"]) < since:
            continue
        if record["type"] == "feedback":
            feedback[record["lesson"]].append(record)
        elif record["type"] == "miss":
            key = " ".join(record["query"].casefold().split())
            group = misses.setdefault(key, {"query": record["query"], "signal_ids": [], "count": 0})
            group["signal_ids"].append(record["id"])
            group["count"] += 1
    scores = [{"lesson": name, "score": sum(item["score"] for item in values),
               "signal_ids": [item["id"] for item in values]} for name, values in sorted(feedback.items())]
    stale = []
    today = date.today()
    for entry in entries(root):
        raw = entry["meta"].get("last_hit")
        if raw:
            last_hit = date.fromisoformat(raw)
            reviewed_raw = entry["meta"].get("reviewed")
            try:
                reviewed = date.fromisoformat(reviewed_raw) if reviewed_raw else None
            except ValueError:
                reviewed = None
            if reviewed is not None and reviewed > today:
                reviewed = None
            if (today - max(last_hit, reviewed or last_hit)).days > 90:
                item = {**public(entry), "last_hit": raw}
                if reviewed is not None:
                    item["reviewed"] = reviewed_raw
                stale.append(item)
    return {"drafts": page([public(e) for e in entries(root, drafts=True)], limit),
            "open_reports": page([r for r in pending if r["type"] == "report"], limit),
            "negative_feedback": page([r for r in scores if r["score"] <= -1], limit),
            "misses": page(list(misses.values()), limit), "stale": page(stale, limit),
            "helpful": page([r for r in scores if r["score"] > 0], limit), "bad_lines": bad}


def learn(root, args):
    if not NAME.fullmatch(args.name):
        raise ValueError("name 必須是 kebab-case 代號")
    for raw in (args.description, args.scope, *([args.session] if args.session is not None else [])):
        if not raw.strip() or "\n" in raw or "\r" in raw:
            raise ValueError("草稿欄位必須是非空單行文字")
    scopes = scope_list(args.scope)
    if not scopes or any(s.casefold() in {"claude", "codex"} for s in scopes):
        raise ValueError("scope 必須是 all 或 repo 名稱，不能是工具名")
    keywords = []
    for part in re.findall(r"[^\W_]+", args.description):
        if re.search(r"[\u3400-\u4dbf\u4e00-\u9fff]", part):
            keywords.extend(part[index:index + 2] for index in range(len(part) - 1))
        else:
            keywords.append(part)
    keywords = list(dict.fromkeys(term.casefold() for term in [*keywords, *args.name.split("-")]))
    similar = search(root, keywords, require_all=False)[:5]
    if args.merge_into:
        require_lesson(root, args.merge_into)
    if any(e["name"] == args.name for e in entries(root)):
        raise ValueError(f"已有同名條目，請改用 --merge-into {args.name} 並另取草稿代號")
    if any(e["name"] == args.name for e in entries(root, drafts=True)):
        raise ValueError(f"已有同名草稿：{args.name}")
    body = Path(args.body_file).read_text(encoding="utf-8")
    today = date.today()
    path = root / "inbox" / f"{today:%Y%m%d}-{args.source}-{args.name}.md"
    fields = {"name": args.name, "description": args.description,
              "scope": scopes[0] if len(scopes) == 1 else scopes, "source": args.source}
    if args.session:
        fields["session"] = args.session
    fields["date"] = today.isoformat()
    if args.merge_into:
        fields["merge_into"] = args.merge_into
    content = "---\n" + "\n".join(f"{k}: {encoded(v)}" for k, v in fields.items()) + "\n---\n\n" + body
    result = {"type": "draft", "path": str(path), "content": content, "similar": similar, "unverified": True}
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("x", encoding="utf-8", newline="\n") as stream:
            stream.write(content)
    except FileExistsError as exc:
        raise ValueError(f"已有同名草稿：{path.name}") from exc
    except OSError as exc:
        raise WriteFailure(result, exc) from exc
    return result


def prune(root, days):
    path = root / "inbox" / "signals.jsonl"
    records, bad = read_signals(path)
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)
    resolutions = {}
    for record in records:
        if record["type"] == "resolve":
            for target in record["signal_ids"]:
                resolutions[target] = max(timestamp(record["ts"]), resolutions.get(target, datetime.min.replace(tzinfo=timezone.utc)))
    removed = {r["id"] for r in records if r["type"] != "resolve" and resolutions.get(r["id"], cutoff) < cutoff}
    if not removed:
        return {"removed_signals": 0, "bad_lines": bad}
    valid = {r["id"]: r for r in records}
    kept = []
    for line in path.read_bytes().splitlines(keepends=True):
        try:
            raw = json.loads(line)
            record = valid.get(raw.get("id")) if isinstance(raw, dict) else None
        except ValueError:
            record = None
        if record is None:
            kept.append(line)
        elif record["id"] not in removed:
            if record["type"] == "resolve":
                targets = [target for target in record["signal_ids"] if target not in removed]
                if not targets:
                    continue
                if targets != record["signal_ids"]:
                    line = (encoded({**record, "signal_ids": targets}) + "\n").encode("utf-8")
            kept.append(line)
    content = b"".join(kept)
    temporary = path.with_name(f".signals-{secrets.token_hex(8)}.tmp")
    try:
        with temporary.open("xb") as stream:
            stream.write(content)
        temporary.replace(path)
    except OSError as exc:
        raise WriteFailure({"type": "prune", "path": str(path), "content": content.decode("utf-8", errors="replace")}, exc) from exc
    finally:
        try:
            temporary.unlink(missing_ok=True)
        except OSError:
            pass
    return {"removed_signals": len(removed), "bad_lines": bad}


class Parser(argparse.ArgumentParser):
    def error(self, message):
        raise ValueError(message)

    def print_help(self, file=None):
        print(encoded({"help": self.format_help()}), file=file or sys.stdout)


def positive(raw):
    value = int(raw)
    if value < 1:
        raise ValueError("數字必須大於零")
    return value


def parser():
    cli = Parser(description="共用教訓庫動作")
    commands = cli.add_subparsers(dest="command", required=True)
    cmd = commands.add_parser("search", help="搜尋條目與草稿")
    cmd.add_argument("keywords", nargs="+")
    cmd.add_argument("--scope")
    cmd.add_argument("--limit", type=positive, default=5)
    cmd = commands.add_parser("learn", help="寫入未審核草稿")
    cmd.add_argument("--source", choices=("claude", "codex"), required=True)
    for key in ("name", "description", "scope", "body-file"):
        cmd.add_argument("--" + key, required=True)
    cmd.add_argument("--merge-into")
    cmd.add_argument("--session")
    cmd = commands.add_parser("report", help="回報問題")
    cmd.add_argument("lesson")
    cmd.add_argument("--type", dest="report_type", choices=("wrong", "outdated", "duplicate", "missing"), required=True)
    cmd.add_argument("--detail", required=True)
    cmd = commands.add_parser("feedback", help="記錄使用評分")
    cmd.add_argument("lesson")
    cmd.add_argument("--score", type=int, choices=(-1, 1), required=True)
    cmd.add_argument("--comment", default="")
    cmd = commands.add_parser("triage", help="列出六類分診結果")
    cmd.add_argument("--days", type=positive, default=30)
    cmd.add_argument("--limit", type=positive, default=20)
    cmd = commands.add_parser("resolve", help="結案訊號")
    cmd.add_argument("signal_ids", nargs="+")
    cmd.add_argument("--action", choices=("fixed", "rejected", "merged", "noted"), required=True)
    cmd.add_argument("--note", default="")
    cmd = commands.add_parser("prune", help="清理逾期已結案訊號")
    cmd.add_argument("--older-than", type=positive, default=30)
    return cli


def run(args, root):
    command = args.command
    if command == "search":
        if any(not word.strip() for word in args.keywords):
            raise ValueError("關鍵字不得空白")
        results = search(root, args.keywords, args.scope)
        result = page(results, args.limit)
        if not results:
            record = signal("miss", query=" ".join(args.keywords), scope=args.scope)
            append_signal(root, record)
            result["signal"] = record
        else:
            record = {"type": "hit", "ts": datetime.now(timezone.utc).isoformat(),
                      "repo": repo_name(Path.cwd()), "query": " ".join(args.keywords),
                      "scope": args.scope, "total": len(results),
                      "returned": [item["name"] for item in result["items"]]}
            try:
                append_json_line(root / "inbox" / "usage.jsonl", record)
            except OSError as exc:
                result["usage_error"] = f"寫入失敗：{exc}"
        return result
    if command == "learn":
        return learn(root, args)
    if command in {"report", "feedback"}:
        if command == "feedback" or args.report_type != "missing":
            require_lesson(root, args.lesson)
        fields = {"lesson": args.lesson}
        fields.update({"report_type": args.report_type, "detail": args.detail} if command == "report"
                      else {"score": args.score, "comment": args.comment})
        record = signal(command, **fields)
        append_signal(root, record)
        return record
    if command == "triage":
        return triage(root, args.days, args.limit)
    if command == "resolve":
        records, _ = read_signals(root / "inbox" / "signals.jsonl")
        known = {r["id"] for r in records if r["type"] != "resolve"}
        if set(args.signal_ids) - known:
            raise ValueError("訊號不存在：" + ", ".join(sorted(set(args.signal_ids) - known)))
        record = signal("resolve", signal_ids=list(dict.fromkeys(args.signal_ids)), action=args.action, note=args.note)
        append_signal(root, record)
        return record
    return prune(root, args.older_than)


def main():
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    try:
        args = parser().parse_args()
        result = run(args, Path(os.environ.get("LESSONS_DIR", str(Path.home() / ".claude" / "lessons"))))
    except WriteFailure as exc:
        print(encoded(exc.payload))
        return 1
    except (ValueError, OSError) as exc:
        print(encoded({"error": str(exc)}))
        return 2
    print(encoded(result))
    return 0


if __name__ == "__main__":
    sys.exit(main())
