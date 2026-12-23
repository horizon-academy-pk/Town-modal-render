#!/usr/bin/env bash
# fetch.sh <job id> <part|film|none> : private job files -> /tmp/job, private sources -> /tmp/src. Prints nothing private.
set -euo pipefail
id=$1; what=$2; [[ "$id" =~ ^[a-z0-9-]+$ ]] || { echo "bad job id"; exit 1; }
url="https://x-access-token:${TOKEN}@github.com/${SRC}"
get() { for i in 1 2 3; do "$@" >/dev/null 2>&1 && return 0; rm -rf "${@: -1}"; sleep $((i*15)); done; return 1; }
get git clone -q --depth 1 -b runner "$url" /tmp/runner || { echo "::error::cannot read the private repo"; exit 1; }
cp -r "/tmp/runner/runs/$id" /tmp/job 2>/dev/null || { echo "::error::job not found"; exit 1; }
[ "$what" = none ] && exit 0
br=$(python3 -c "import json;print(json.load(open('/tmp/job/plan.json'))['branch'])")
get git clone -q --depth 1 --filter=blob:none --no-checkout -b "$br" "$url" /tmp/src || { echo "::error::cannot read the sources"; exit 1; }
cd /tmp/src
python3 -c "import json;print('\n'.join(json.load(open('/tmp/job/plan.json'))['$what']))" | git sparse-checkout set --no-cone --stdin >/dev/null 2>&1
for i in 1 2 3; do git checkout -q >/dev/null 2>&1 && exit 0; sleep $((i*15)); done; echo "::error::cannot read the sources"; exit 1
