#!/usr/bin/env bash
# Append one line to runs.jsonl on the ops-ledger branch, creating the branch the first time.
# Usage: tools/ledger_record.sh <job> <status> <trigger> <schedule_utc>
set -euo pipefail
job="$1"; status="$2"; trigger="$3"; schedule="$4"
url="${GITHUB_SERVER_URL:-https://github.com}/${GITHUB_REPOSITORY:-local}/actions/runs/${GITHUB_RUN_ID:-0}"
git worktree remove --force ledger 2>/dev/null || true; rm -rf ledger; git worktree prune
if git fetch -q origin ops-ledger 2>/dev/null; then
  git worktree add -q ledger FETCH_HEAD
  (cd ledger && git checkout -q -B ops-ledger)
else
  git worktree add -q --detach ledger
  (cd ledger && git checkout -q --orphan ops-ledger && git rm -rfq . && printf '# Operations ledger\n\nOne line per scheduled run. Written by tools/ledger_record.sh.\n' > README.md)
fi
python -m shadow.ledger record --file ledger/runs.jsonl --status "$status" \
  --started "${STARTED:-$(date -u +%FT%TZ)}" --trigger "$trigger" --schedule-utc "$schedule" --summary "${SUMMARY:-none}" --run-url "$url"
cd ledger
git add runs.jsonl README.md 2>/dev/null || git add runs.jsonl
git -c user.name="github-actions[bot]" -c user.email="41898282+github-actions[bot]@users.noreply.github.com" \
  commit -qm "ledger: $job $status"
for i in 1 2 3; do
  git push -q origin ops-ledger && exit 0
  git pull -q --rebase origin ops-ledger || true
done
echo "could not push the ledger line" >&2
exit 1
