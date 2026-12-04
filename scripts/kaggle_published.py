"""Tell whether the latest Kaggle version carries the data committed here.

Each upload's version notes end with "(commit <sha>)", the last commit that changed the
published files. A scheduled run compares that with the repository and publishes again
when they differ, so a failed upload is retried by the next run instead of waiting for
new data.

It also lists the account's notebooks on this dataset that are due for a re-run (stale=<refs>):
their last run started before the latest version was created and at least a week ago (or they
never ran). The notebooks are refreshed about once a week rather than with every daily version,
which keeps the account's Kaggle CPU slots free for competition notebooks; one skipped because
every slot was taken stays due and is re-run by a later scheduled run once a slot is free.

Usage: python scripts/kaggle_published.py <owner>/<dataset> <commit> [<notebook ref> ...]
Writes behind=true|false and stale=<space-separated refs> to $GITHUB_OUTPUT (if set) and prints them.
"""
from __future__ import annotations

import os
import re
import sys
from datetime import datetime, timedelta, timezone

RERUN_EVERY = timedelta(days=7)
NOTES_COMMIT = re.compile(r"\(commit ([0-9a-f]{7,40})\)")


def notes_commit(notes: str | None) -> str | None:
    m = NOTES_COMMIT.search(notes or "")
    return m.group(1) if m else None


def is_behind(published: str | None, commit: str) -> bool:
    # short and full hashes of the same commit share a prefix; no marker = an older upload
    return not published or not (commit.startswith(published) or published.startswith(commit))


def stale_refs(version_created, last_runs: dict, refs: list[str], now) -> list[str]:
    # due: never ran, or last ran before the latest version and at least RERUN_EVERY ago
    def due(t):
        return t is None or (t < version_created and t <= now - RERUN_EVERY)
    return [r for r in refs if due(last_runs.get(r))]


def latest_version(dataset: str):
    from kaggle.api.kaggle_api_extended import KaggleApi
    from kagglesdk.datasets.types.dataset_api_service import ApiGetDatasetRequest

    api = KaggleApi()
    api.authenticate()
    owner, slug = dataset.split("/")
    req = ApiGetDatasetRequest()
    req.owner_slug = owner
    req.dataset_slug = slug
    with api.build_kaggle_client() as kaggle:
        ds = kaggle.datasets.dataset_api_client.get_dataset(req)
    versions = [v for v in (ds.versions or []) if v]
    if not versions:
        raise SystemExit(f"{dataset}: no versions returned")
    v = max(versions, key=lambda v: v.version_number)
    return v.version_number, v.version_notes or "", v.creation_date


def notebook_last_runs(dataset: str) -> dict:
    from kaggle.api.kaggle_api_extended import KaggleApi
    from kagglesdk.kernels.types.kernels_api_service import ApiListKernelsRequest

    api = KaggleApi()
    api.authenticate()
    req = ApiListKernelsRequest()
    req.user = dataset.split("/")[0]
    req.dataset = dataset
    req.page_size = 100
    with api.build_kaggle_client() as kaggle:
        kernels = kaggle.kernels.kernels_api_client.list_kernels(req).kernels or []
    return {k.ref: k.last_run_time for k in kernels if k}


def main() -> None:
    dataset, commit, refs = sys.argv[1], sys.argv[2], sys.argv[3:]
    number, notes, created = latest_version(dataset)
    published = notes_commit(notes)
    behind = is_behind(published, commit)
    print(f"Kaggle version {number} (created {created}): {notes!r}; repository data commit {commit}")
    stale = []
    if refs:
        try:
            last_runs = notebook_last_runs(dataset)
        except Exception as e:  # the catch-up is a convenience: never fail the run over it
            print(f"::warning::could not list the notebooks' last runs ({e}); no catch-up this run")
            last_runs = {r: created for r in refs}
        for r in refs:
            print(f"{r}: last run {last_runs.get(r)}")
        now = datetime.now(timezone.utc)
        if created.tzinfo is None:  # the SDK returns naive UTC times
            now = now.replace(tzinfo=None)
        stale = stale_refs(created, last_runs, refs, now)
    lines = [f"behind={'true' if behind else 'false'}", f"stale={' '.join(stale)}"]
    print("\n".join(lines))
    out = os.environ.get("GITHUB_OUTPUT")
    if out:
        with open(out, "a") as f:
            f.write("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
