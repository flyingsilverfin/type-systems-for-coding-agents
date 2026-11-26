"""Grade a Python workspace on one task's visible + hidden (t2..t5) scripts with tiers/t5/grade.py.

usage: grade_ws.py <task> <workspace> [log]   -> prints the grade summary JSON
"""
import json, shutil, subprocess, sys, tempfile
from pathlib import Path
TD = Path("/home/user/agentbench/toydb/tasks")
task, ws = sys.argv[1], sys.argv[2]
log = sys.argv[3] if len(sys.argv) > 3 else f"/home/user/agentbench/build_t5d/grade_{task}.log"
with tempfile.TemporaryDirectory(dir="/home/user/agentbench/build_t5d") as tmp:
    s = Path(tmp) / "scripts"; (s / "sql").mkdir(parents=True); (s / "cluster").mkdir()
    for f in (TD / task / "visible").iterdir(): shutil.copy(f, s / "sql" / f.name)
    for n in range(2, 6):
        for k in ("sql", "cluster"):
            d = TD / task / f"hidden_t{n}" / k
            if d.exists():
                for f in d.iterdir(): shutil.copy(f, s / k / f.name)
    j = Path(tmp) / "g.json"
    subprocess.run([sys.executable, "/home/user/agentbench/toydb/tiers/t5/grade.py", "python", ws, str(s), "--json", str(j),
                    "--log", log, "--timeout", "1200"], capture_output=True, text=True)
    g = json.loads(j.read_text())
sc = g.get("scripts", {})
print(json.dumps(dict(build_ok=g.get("build_ok"), scripts_passed=sum(v == "pass" for v in sc.values()), scripts_total=len(sc),
                      failing=[k for k, v in sc.items() if v != "pass"], regression=g.get("regression"), log=log), indent=1))
