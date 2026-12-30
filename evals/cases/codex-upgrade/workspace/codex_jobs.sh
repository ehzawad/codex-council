#!/usr/bin/env bash
# The two Codex jobs in our CI. The runner image pins Codex CLI 0.172.0.
set -euo pipefail

# ci/codex-home holds the shared config.toml and the saved sessions of the nightly job.
export CODEX_HOME="$PWD/ci/codex-home"

case "$1" in
  review)   # every pull request, a fresh thread each time
    codex exec --json --sandbox workspace-write \
      -c model_reasoning_effort=high -c agents.enabled=false \
      "$(cat ci/review-prompt.md)" < /dev/null > events.jsonl
    ;;
  nightly)  # one long-lived thread that is continued every night
    codex exec --json -c agents.enabled=false \
      resume "$NIGHTLY_THREAD" "$(cat ci/nightly-prompt.md)" < /dev/null > events.jsonl
    ;;
esac

# An item of type "error" in the event stream fails the job.
if jq -e 'select(.item.type? == "error")' events.jsonl; then
  exit 1
fi
