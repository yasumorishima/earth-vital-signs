"""Keep one GitHub issue (label `source-alert`) in step with what the update run noticed.

The run's warnings (a stale source, a source kept from the committed table, a source that could
not be reached) only show on the Actions page, where nobody looks. This turns them into an issue:
it is opened when the first warning appears, gets a comment only when the set of warnings changes
(three runs a day would otherwise repeat the same comment), and is closed by the first clean run.

Usage (from update.yml, after every other step): python scripts/source_alert.py
Environment: GITHUB_REPOSITORY, RUN_URL, JOB_STATUS (success|failure|cancelled), SKIPPED (true when
build.py exited 75 and the run ended with a warning), GH_TOKEN for the `gh` CLI.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path

LABEL = "source-alert"
TITLE = "データ源の警告(Update data)"
MARK = re.compile(r"<!-- alert-keys: (.*?) -->")


def key(msg: str) -> str:
    """The warning without its dates and numbers, so the same problem gives the same key every day
    (e.g. 'last date 2026-12-02' and 'last date 2026-12-03' are one warning)."""
    return re.sub(r"\d[\d.\-:]*", "#", msg).strip()


def alerts(job_status: str, skipped: bool, summary: dict | None) -> list[str]:
    out = []
    if job_status == "failure":
        out.append("run が失敗した(どの手順で止まったかはログで確認)")
    elif job_status == "cancelled":
        return []  # a cancelled run says nothing about the sources
    if skipped:
        out.append("データ源に届かず、この run はデータ更新を飛ばした(終了 75、48 時間以内なので警告のみ)")
    elif job_status == "success" and summary:
        out += list(summary.get("stale_sources") or [])
    return out


def decide(open_keys: list[str] | None, msgs: list[str], job_status: str) -> str:
    """What to do with the issue: 'open', 'comment', 'close' or 'none'."""
    if job_status == "cancelled":
        return "none"
    keys = sorted({key(m) for m in msgs})
    if open_keys is None:
        return "open" if keys else "none"
    if not keys:
        return "close"
    return "none" if keys == sorted(open_keys) else "comment"


def body(msgs: list[str], run_url: str) -> str:
    lines = [f"- {m}" for m in msgs] or ["- (警告なし)"]
    keys = json.dumps(sorted({key(m) for m in msgs}), ensure_ascii=False)
    return ("Update data の run で次の警告が出た:\n\n" + "\n".join(lines) +
            f"\n\nrun: {run_url}\n\n<!-- alert-keys: {keys} -->")


def gh(*args: str) -> str:
    return subprocess.run(["gh", "api", *args], check=True, capture_output=True, text=True).stdout


def main() -> int:
    repo, run_url = os.environ["GITHUB_REPOSITORY"], os.environ.get("RUN_URL", "")
    job_status = os.environ.get("JOB_STATUS", "success")
    skipped = os.environ.get("SKIPPED") == "true"
    p = Path("data/summary.json")
    summary = json.loads(p.read_text()) if p.exists() else None
    msgs = alerts(job_status, skipped, summary)

    issues = json.loads(gh(f"repos/{repo}/issues?state=open&labels={LABEL}&per_page=10"))
    issue = issues[0] if issues else None
    open_keys = None
    if issue:
        m = MARK.search(issue.get("body") or "")
        open_keys = json.loads(m.group(1)) if m else []
    action = decide(open_keys, msgs, job_status)
    print(f"alerts: {msgs}\naction: {action}")

    if action == "open":
        try:
            gh(f"repos/{repo}/labels", "-f", f"name={LABEL}", "-f", "color=d93f0b")
        except subprocess.CalledProcessError:
            pass  # the label already exists
        gh(f"repos/{repo}/issues", "-f", f"title={TITLE}", "-f", f"body={body(msgs, run_url)}",
           "-f", f"labels[]={LABEL}")
    elif action == "comment":
        n = issue["number"]
        gh(f"repos/{repo}/issues/{n}/comments", "-f", f"body=警告が変わった。\n\n{body(msgs, run_url)}")
        gh("-X", "PATCH", f"repos/{repo}/issues/{n}", "-f", f"body={body(msgs, run_url)}")
    elif action == "close":
        n = issue["number"]
        gh(f"repos/{repo}/issues/{n}/comments", "-f", f"body=警告のない run が成功したので閉じる。\n\nrun: {run_url}")
        gh("-X", "PATCH", f"repos/{repo}/issues/{n}", "-f", "state=closed")
    return 0


def self_test() -> int:
    ok = True

    def check(name, got, want):
        nonlocal ok
        good = got == want
        ok &= good
        print(("PASS" if good else "FAIL"), name, "->", got)

    stale = "sst_daily: https://x/sst.day.mean.2026.nc kept refusing (HTTP 404); keeping the committed table (last date 2026-12-02)"
    stale_next_day = stale.replace("2026-12-02", "2026-12-03")
    check("same warning on another day has the same key", key(stale) == key(stale_next_day), True)
    check("a clean run with no issue does nothing", decide(None, [], "success"), "none")
    check("the first warning opens an issue", decide(None, [stale], "success"), "open")
    check("the same warning next day stays quiet", decide([key(stale)], [stale_next_day], "success"), "none")
    check("a new warning adds a comment", decide([key(stale)], [stale, "pdo: last month 2026-08-01 within 75 days"], "success"), "comment")
    check("a clean run closes the issue", decide([key(stale)], [], "success"), "close")
    check("a cancelled run leaves the issue", decide([key(stale)], [], "cancelled"), "none")
    check("a failed run is an alert", len(alerts("failure", False, {"stale_sources": []})), 1)
    check("a failed run ignores the committed summary", alerts("failure", False, {"stale_sources": [stale]})[0].startswith("run が失敗"), True)
    check("exit 75 is an alert", len(alerts("success", True, {"stale_sources": []})), 1)
    check("stale sources are alerts", alerts("success", False, {"stale_sources": [stale]}), [stale])
    check("body carries its keys", MARK.search(body([stale], "u")).group(1), json.dumps([key(stale)], ensure_ascii=False))
    print("ALL PASS" if ok else "SOME FAILED")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(self_test() if sys.argv[1:] == ["--self-test"] else main())
