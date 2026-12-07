#!/usr/bin/env bash
# The shell for every `run:` step of update.yml (defaults.run.shell). It runs the step's script the
# way the default shell does (bash -e) and keeps a copy of its output in $RUNNER_TEMP, so that
# scripts/source_alert.py can quote the error lines of a failed step in the source-alert issue.
# The step's exit status is kept (pipefail), and ::warning:: lines still reach the runner.
set -o pipefail
bash -e "$1" 2>&1 | tee "${RUNNER_TEMP:-/tmp}/step-${GITHUB_ACTION:-step}.log"
