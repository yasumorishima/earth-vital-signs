"""Keep one GitHub issue (label `source-alert`) in step with what the update run noticed.

The run's warnings (a stale source, a source kept from the committed table, a source that could
not be reached) only show on the Actions page, where nobody looks. This turns them into an issue:
it is opened when the first warning appears, gets a comment only when the set of warnings changes
(three runs a day would otherwise repeat the same comment), and is closed by the first clean run.

Usage (from update.yml, after every other step): python scripts/source_alert.py
When the run failed, the issue names the failed step, quotes its error lines (each `run:` step's
output is copied by scripts/ci_step.sh) and starts with a verdict: 対応が必要 (needs action) or
放置でよい (the next scheduled run fixes it). The verdict comes from fixed patterns per step; a
failure that matches none of them is 対応が必要.

Environment: GITHUB_REPOSITORY, RUN_URL, JOB_STATUS (success|failure|cancelled), SKIPPED (true when
build.py exited 75 and the run ended with a warning), STEPS (toJSON(steps)), LOG_DIR (runner.temp),
GH_TOKEN for the `gh` CLI.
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
ACT, LEAVE = "対応が必要", "放置でよい"

# update.yml's steps in order, with the name used in the issue
STEP_NAMES = {
    "checkout": "checkout", "setup": "Python の準備", "pip": "依存の導入",
    "test_get": "テスト(test_get.py)", "test_derived": "テスト(test_derived.py)",
    "test_alert": "テスト(source_alert.py --self-test)", "build": "Build and gate(build.py)",
    "commit": "Commit data", "kaggle": "Kaggle の確認", "publish": "Kaggle への公開",
    "test_globe": "テスト(test_globe.py)", "charts": "README の図",
    "pages_on": "GitHub Pages の確認", "pages_pack": "3D ページの梱包",
}
# a dropped connection, a timeout or a 5xx from GitHub, PyPI or Kaggle: the next run retries
TRANSIENT = re.compile(r"(HTTP|status|error)\D{0,12}\b(50[0-4]|429)\b|\b(50[0-4]|429) (Server Error|"
                       r"Internal|Bad Gateway|Service Unavailable|Gateway Time|Too Many)|timed? ?out|Connection (reset|refused|aborted)|"
                       r"Could not resolve host|Temporary failure in name resolution|"
                       r"Network is unreachable|RemoteDisconnected|operation was canceled", re.I)
AUTH = re.compile(r"\b40[13]\b|Unauthorized|Forbidden|credentials", re.I)
ERRLINE = re.compile(r"^(FAIL |::error|##\[error\]|error:|fatal:|[\w.]*(Error|Exception)\b.*:)|"
                     r"\b(error|failed)\b", re.I)


def failed_step(steps: dict) -> str | None:
    """The first step (in update.yml's order) whose outcome is failure."""
    for sid in STEP_NAMES:
        if (steps.get(sid) or {}).get("outcome") == "failure":
            return sid
    return None


def error_lines(log: str, n: int = 5) -> list[str]:
    """The gate FAIL lines if there are any, else the last lines that look like an error."""
    lines = [ln.rstrip() for ln in log.splitlines() if ln.strip()]
    fails = [ln for ln in lines if ln.startswith("FAIL ")]
    # a Python traceback ends with the exception line, the first unindented line after "Traceback"
    tb = [i for i, ln in enumerate(lines) if ln.startswith("Traceback (most recent call last)")]
    exc = [ln for ln in lines[tb[-1] + 1:] if not ln[0].isspace()][:1] if tb else []
    pick = (fails[:n] if fails else exc or
            [ln for ln in lines if not ln[0].isspace() and ERRLINE.search(ln)][-n:])
    return [ln[:300] for ln in pick]


def classify(sid: str | None, log: str) -> tuple[str, str]:
    """(what kind of failure, verdict). Anything not recognised is 対応が必要."""
    if sid is None:
        return "失敗した手順が分からない", ACT
    if sid.startswith("test_"):
        return "テストの失敗(コードか依存の変化)", ACT
    if sid.startswith("pages_"):
        return "GitHub への問い合わせか受け渡しの失敗(データと README の図は更新済み。続くなら対応)", LEAVE
    if sid == "build":
        if any(ln.startswith("FAIL ") for ln in log.splitlines()):
            return "ゲートが FAIL(データの中身が基準を外れた。何も書いていない)", ACT
        if "source unreachable" in log:
            return "データ源に 48 時間以上届かない(または手動実行で届かない)", ACT
        if re.search(r"HTTPError|URLError|HTTP Error", log):
            return "データ取得元が想定外の応答(URL や公開の変化を調べる)", ACT
        return "build.py の失敗", ACT
    if not log:
        return "ログが取れない手順の失敗", ACT
    # globe.py reports its own download trouble and carries on, so that is never why the step failed
    log = "\n".join(ln for ln in log.splitlines() if not ln.startswith("globe.gif:") and not ln.endswith("; retrying"))
    log = "\n".join(log.splitlines()[-30:])  # the end of the step, not progress lines from earlier
    if sid in ("kaggle", "publish") and AUTH.search(log):
        return "Kaggle の認証の失敗(資格情報を確かめる)", ACT
    if sid in ("checkout", "setup", "pip", "commit", "kaggle", "publish", "charts") and TRANSIENT.search(log):
        where = {"kaggle": "Kaggle", "publish": "Kaggle"}.get(sid, "GitHub/PyPI")
        return f"{where} 側の一時的な失敗(次の定期実行がやり直す)", LEAVE
    if sid == "commit" and re.search(r"rejected|fetch first|non-fast-forward", log):
        return "push の競合(次の定期実行がやり直す)", LEAVE
    return "想定していない型の失敗", ACT


def key(msg: str) -> str:
    """The warning without its dates and numbers, so the same problem gives the same key every day
    (e.g. 'last date 2026-12-02' and 'last date 2026-12-03' are one warning)."""
    return re.sub(r"\d[\d.\-:]*", "#", msg).strip()


def alerts(job_status: str, skipped: bool, summary: dict | None,
           failure: tuple[str | None, str, str] | None = None, charts_log: str = "") -> list[str]:
    out = []
    if job_status == "failure":
        sid, kind, verdict = failure or (None, "失敗した手順が分からない", ACT)
        out.append(f"run が失敗した:{STEP_NAMES.get(sid, '不明な手順')} — {kind}【{verdict}】")
    elif job_status == "cancelled":
        return []  # a cancelled run says nothing about the sources
    if skipped:
        out.append("データ源に届かず、この run はデータ更新を飛ばした(終了 75、48 時間以内なので警告のみ)")
    elif job_status == "success" and summary:
        out += list(summary.get("stale_sources") or [])
        # globe.py could not draw globe.gif and kept the one already published
        out += [ln[5:].strip() for ln in charts_log.splitlines() if ln.startswith("KEPT ")]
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


def verdict(msgs: list[str]) -> str:
    """A failure carries its own verdict; the other warnings (a source kept from the committed table,
    exit 75 within 48 hours) are 放置でよい, since the 14-day and 48-hour limits fail the run later."""
    return ACT if any(f"【{ACT}】" in m for m in msgs) else LEAVE


def body(msgs: list[str], run_url: str, errors: list[str] | None = None) -> str:
    lines = [f"- {m}" for m in msgs] or ["- (警告なし)"]
    keys = json.dumps(sorted({key(m) for m in msgs}), ensure_ascii=False)
    head = (f"**{ACT}**" if verdict(msgs) == ACT else
            f"**{LEAVE}**(次の定期実行で直るはず。続くと期限切れでゲートが落ち、そのとき「{ACT}」になる)")
    err = ("\n\nエラー行:\n```\n" + "\n".join(errors) + "\n```") if errors else ""
    return (head + "\n\nUpdate data の run で次の警告が出た:\n\n" + "\n".join(lines) + err +
            f"\n\nrun: {run_url}\n\n<!-- alert-keys: {keys} -->")


def gh(*args: str) -> str:
    return subprocess.run(["gh", "api", *args], check=True, capture_output=True, text=True).stdout


def main() -> int:
    repo, run_url = os.environ["GITHUB_REPOSITORY"], os.environ.get("RUN_URL", "")
    job_status = os.environ.get("JOB_STATUS", "success")
    skipped = os.environ.get("SKIPPED") == "true"
    p = Path("data/summary.json")
    summary = json.loads(p.read_text()) if p.exists() else None
    failure, errors = None, []
    if job_status == "failure":
        sid = failed_step(json.loads(os.environ.get("STEPS") or "{}"))
        log = ""
        if sid:
            lp = Path(os.environ.get("LOG_DIR", "/tmp")) / f"step-{sid}.log"
            log = lp.read_text(errors="replace") if lp.exists() else ""
        failure, errors = (sid, *classify(sid, log)), error_lines(log)
    cp = Path(os.environ.get("LOG_DIR", "/tmp")) / "step-charts.log"
    msgs = alerts(job_status, skipped, summary, failure, cp.read_text(errors="replace") if cp.exists() else "")

    issues = json.loads(gh(f"repos/{repo}/issues?state=open&labels={LABEL}&per_page=10"))
    issue = issues[0] if issues else None
    open_keys = None
    if issue:
        m = MARK.search(issue.get("body") or "")
        open_keys = json.loads(m.group(1)) if m else []
    action = decide(open_keys, msgs, job_status)
    print(f"alerts: {msgs}\nerrors: {errors}\naction: {action}")

    if action == "open":
        try:
            gh(f"repos/{repo}/labels", "-f", f"name={LABEL}", "-f", "color=d93f0b")
        except subprocess.CalledProcessError:
            pass  # the label already exists
        gh(f"repos/{repo}/issues", "-f", f"title={TITLE}", "-f", f"body={body(msgs, run_url, errors)}",
           "-f", f"labels[]={LABEL}")
    elif action == "comment":
        n = issue["number"]
        gh(f"repos/{repo}/issues/{n}/comments", "-f", f"body=警告が変わった。\n\n{body(msgs, run_url, errors)}")
        gh("-X", "PATCH", f"repos/{repo}/issues/{n}", "-f", f"body={body(msgs, run_url, errors)}")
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
    r207 = ("sst 2026: 340 days in 26s\nTraceback (most recent call last):\n  File \"build.py\", line 149, in get\n"
            "urllib.error.HTTPError: HTTP Error 404: Not Found\n")
    check("first failed step in workflow order", failed_step({"commit": {"outcome": "skipped"},
          "build": {"outcome": "failure"}, "test_get": {"outcome": "success"}}), "build")
    check("run #207 (NCEI 404) needs action", classify("build", r207)[1], ACT)
    check("run #207 error line", error_lines(r207), ["urllib.error.HTTPError: HTTP Error 404: Not Found"])
    gate = "PASS a\nFAIL sst: last date 2026-11-01 within 14 days\nPASS b\n"
    check("a gate FAIL needs action and is quoted", (classify("build", gate)[1], error_lines(gate)),
          (ACT, ["FAIL sst: last date 2026-11-01 within 14 days"]))
    check("a test failure needs action", classify("test_get", "SOME FAILED")[1], ACT)
    check("a push race can be left", classify("commit", "! [rejected] main -> main (fetch first)")[1], LEAVE)
    check("a GitHub 502 on push can be left", classify("commit", "error: RPC failed; HTTP 502")[1], LEAVE)
    check("Kaggle 503 can be left", classify("publish", "503 Service Unavailable")[1], LEAVE)
    check("Kaggle 401 needs action", classify("publish", "401 Client Error: Unauthorized")[1], ACT)
    check("a number like 500 rows is not a 5xx", classify("charts", "drew 500 rows\nKeyError: 'x'")[1], ACT)
    check("an unknown chart failure needs action", classify("charts", "KeyError: 'sst_daily'")[1], ACT)
    check("no log needs action", classify("checkout", "")[1], ACT)
    msg = alerts("failure", False, None, ("build", *classify("build", r207)))
    check("the failure message names the step and verdict", msg,
          [f"run が失敗した:Build and gate(build.py) — データ取得元が想定外の応答(URL や公開の変化を調べる)【{ACT}】"])
    check("the body starts with the verdict", body(msg, "u").startswith(f"**{ACT}**"), True)
    check("a kept table alone can be left", body([stale], "u").startswith(f"**{LEAVE}**"), True)
    check("error lines go in the body but not in the keys",
          key(MARK.search(body(msg, "u", ["x 1"])).group(1)) == key(MARK.search(body(msg, "u", ["y 2"])).group(1)), True)
    check("a failed run ignores the committed summary", alerts("failure", False, {"stale_sources": [stale]})[0].startswith("run が失敗"), True)
    check("exit 75 is an alert", len(alerts("success", True, {"stale_sources": []})), 1)
    check("stale sources are alerts", alerts("success", False, {"stale_sources": [stale]}), [stale])
    kept = "globe.gif(README の地球儀)を描けず、前の絵(2026-12-22)を残した"
    check("a kept globe is an alert that can be left",
          (alerts("success", False, {"stale_sources": []}, None, f"x\nKEPT {kept}\ny"), verdict([kept])), ([kept], LEAVE))
    check("a globe timeout does not hide a refused charts push",
          classify("charts", "globe.gif: TimeoutError: timed out\nremote: error 403")[1], ACT)
    check("a globe kept for too long needs action", verdict([kept + f"【{ACT}】"]), ACT)
    check("body carries its keys", MARK.search(body([stale], "u")).group(1), json.dumps([key(stale)], ensure_ascii=False))
    print("ALL PASS" if ok else "SOME FAILED")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(self_test() if sys.argv[1:] == ["--self-test"] else main())
