#!/usr/bin/env bash
# Build the 36 tier-5d workspaces (degraded Python base, README of tier 2), two at a time.
cd /home/user/agentbench/bench
python3 -c "
import json
for r in json.load(open('runs_t5d_hl.json')):
    _, rest = r['run'].split('_', 1)
    task = rest.rsplit('_', 2)[0]
    print(task, 'python', r['run'], r['model'], r['effort'])
" | xargs -P 2 -L 1 sh -c 'python3 -c "import make_run_toydb as m; m.make(\"$0\",\"$1\",\"$2\",\"$3\",\"$4\",tier=\"t5\",readme_from=\"t2\",src=\"t5d\")" && echo "ok $2" || echo "FAIL $2"'
echo ALLDONE
