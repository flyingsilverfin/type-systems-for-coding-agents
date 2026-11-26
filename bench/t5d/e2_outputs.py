"""E2: actual output of every hidden (t2..t5) and visible script of the six tasks on a Python base.

usage: e2_outputs.py <base_dir> <out_dir>
Copies the base, installs the scripts in the task dirs, runs them with UPDATE_GOLDENFILES=1 so each file is
rewritten with the actual output, and copies the rewritten files to <out_dir>/<task>/{sql,cluster}/.
"""
import os, shutil, subprocess, sys, tempfile
from pathlib import Path

TASKS = ["between_in", "case", "date", "distinct", "alter", "release"]
TD = Path("/home/user/agentbench/toydb/tasks")
base, out = Path(sys.argv[1]), Path(sys.argv[2])
out.mkdir(parents=True, exist_ok=True)
for task in TASKS:
    with tempfile.TemporaryDirectory(dir="/home/user/agentbench/build_t5d") as tmp:
        ws = Path(tmp) / "ws"
        shutil.copytree(base, ws, symlinks=True, ignore=shutil.ignore_patterns("__pycache__", ".git"))
        sql, cl = ws / "tests/sql/testscripts/task", ws / "tests/e2e/scripts/task"
        for d in (sql, cl):
            shutil.rmtree(d, ignore_errors=True); d.mkdir(parents=True)
        for f in (TD / task / "visible").iterdir():
            shutil.copy(f, sql / f.name)
        for n in range(2, 6):
            for kind, dst in (("sql", sql), ("cluster", cl)):
                d = TD / task / f"hidden_t{n}" / kind
                if d.exists():
                    for f in d.iterdir():
                        shutil.copy(f, dst / f.name)
        env = dict(os.environ, UPDATE_GOLDENFILES="1", PYTHONDONTWRITEBYTECODE="1")
        r = subprocess.run([sys.executable, "run_goldenscripts.py", "-q", str(sql), str(cl)], cwd=ws, env=env,
                           capture_output=True, text=True, timeout=3600)
        (out / f"{task}.runner.txt").write_text(r.stdout[-5000:] + r.stderr[-5000:])
        for kind, d in (("sql", sql), ("cluster", cl)):
            dst = out / task / kind
            dst.mkdir(parents=True, exist_ok=True)
            for f in d.iterdir():
                shutil.copy(f, dst / f.name)
    print(task, "done", flush=True)
