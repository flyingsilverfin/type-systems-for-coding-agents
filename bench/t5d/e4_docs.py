"""E4: docstrings and comments identical between two Python bases (multiset per file; new private modules must add none)."""
import ast, collections, io, sys, tokenize
from pathlib import Path
a, b = Path(sys.argv[1]), Path(sys.argv[2])
def docs(p):
    t = ast.parse(p.read_text())
    out = collections.Counter()
    for n in ast.walk(t):
        if isinstance(n, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            d = ast.get_docstring(n, clean=False)
            if d: out[d] += 1
    return out
def comments(p):
    return collections.Counter(tok.string.strip() for tok in tokenize.generate_tokens(io.StringIO(p.read_text()).readline) if tok.type == tokenize.COMMENT)
bad = 0
fa = {p.relative_to(a) for p in a.rglob("*.py") if "__pycache__" not in p.parts}
fb = {p.relative_to(b) for p in b.rglob("*.py") if "__pycache__" not in p.parts}
for r in sorted(fa - fb): print("MISSING", r); bad += 1
for r in sorted(fb - fa):
    d, c = docs(b / r), comments(b / r)
    if d or c: print("NEW FILE WITH DOCS/COMMENTS", r, list(d)[:2], list(c)[:3]); bad += 1
    else: print("new private module (no docs):", r)
for r in sorted(fa & fb):
    for kind, f in (("docstrings", docs), ("comments", comments)):
        x, y = f(a / r), f(b / r)
        if x != y:
            bad += 1; print("DIFF", kind, r, "removed:", list((x - y).elements())[:3], "added:", list((y - x).elements())[:3])
print("E4", "OK" if not bad else f"FAIL ({bad})")
