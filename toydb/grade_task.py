"""Grade a workspace on one task the way the benchmark did: visible + hidden scripts, plus the tier's regression suite.

usage: python3 toydb/grade_task.py <tier> <lang> <task> <workspace> [--log FILE] [--json FILE]

  tier       t1 .. t5, or t5d (the degraded Python base; graded with the tier-5 grader and scripts)
  lang       rust | python
  task       between_in | case | date | distinct | alter | release | bugfix
  workspace  a copy of toydb/tiers/<tier>/<lang> with the change applied

A run passes when it builds, every visible and hidden script passes, and no regression script fails.
Exit code 0 on pass, 1 on fail.
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

TOYDB = Path(__file__).resolve().parent


def hidden_files(tdir: Path, top: int, kind: str) -> list[Path]:
    """Hidden scripts of every tier from t2 up to `top` (kind: sql or cluster)."""
    out: list[Path] = []
    for n in range(2, top + 1):
        d = tdir / f"hidden_t{n}" / kind
        if d.exists():
            out += sorted(d.iterdir())
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("tier")
    ap.add_argument("lang", choices=["rust", "python"])
    ap.add_argument("task")
    ap.add_argument("workspace")
    ap.add_argument("--log", default=None, help="full diffs of failing scripts (default: <workspace>.grade.log)")
    ap.add_argument("--json", default=None, help="write the grade summary here as well")
    ap.add_argument("--timeout", default="1200")
    a = ap.parse_args()

    grader_tier = "t5" if a.tier == "t5d" else a.tier
    top = int(grader_tier[1:])
    tdir = TOYDB / "tasks" / a.task
    ws = Path(a.workspace).resolve()
    log = Path(a.log) if a.log else ws.with_name(ws.name + ".grade.log")
    visible = sorted((tdir / "visible").iterdir())

    with tempfile.TemporaryDirectory() as tmp:
        scripts = Path(tmp) / "scripts"
        sql = scripts / "sql" if top > 1 else scripts
        sql.mkdir(parents=True)
        for f in sorted((tdir / "hidden").iterdir()) + visible + hidden_files(tdir, top, "sql"):
            shutil.copy(f, sql / f.name)
        cluster = hidden_files(tdir, top, "cluster")
        if top > 1 and cluster:
            (scripts / "cluster").mkdir()
            for f in cluster:
                shutil.copy(f, scripts / "cluster" / f.name)
        gj = Path(tmp) / "grade.json"
        subprocess.run([sys.executable, str(TOYDB / "tiers" / grader_tier / "grade.py"), a.lang, str(ws), str(scripts),
                        "--json", str(gj), "--log", str(log), "--timeout", a.timeout])
        g = json.loads(gj.read_text()) if gj.exists() else {"build_ok": False, "scripts": {}, "regression": {}}

    sc = g.get("scripts", {})
    vis = {f.name for f in visible}
    hidden = {k: v for k, v in sc.items() if k not in vis}
    reg = g.get("regression", {})
    res = dict(task=a.task, tier=a.tier, lang=a.lang, build_ok=g.get("build_ok", False),
               visible_passed=sum(sc.get(v) == "pass" for v in vis), visible_total=len(vis),
               hidden_passed=sum(v == "pass" for v in hidden.values()), hidden_total=len(hidden),
               hidden_failing=sorted(k for k, v in hidden.items() if v != "pass"),
               regression_passed=reg.get("passed"), regression_total=reg.get("total"),
               regression_failed=reg.get("failed", []), log=str(log))
    res["pass"] = bool(res["build_ok"] and res["hidden_passed"] == res["hidden_total"]
                       and res["visible_passed"] == res["visible_total"] and not res["regression_failed"])
    out = json.dumps(res, indent=1)
    print(out)
    if a.json:
        Path(a.json).write_text(out + "\n")
    return 0 if res["pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
