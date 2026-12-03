"""Independent, stdlib-only mutation testing used to score the agent's test suite the same way for every agent.

    python mutate.py <project_dir> <module_file_relative> [<module_file> ...] [--max N] [--timeout S]

For each mutant (one AST change in one library source file) the project's pytest suite is run; a mutant is
"killed" when pytest fails. Operators: arithmetic/comparison/boolean operator swaps, constant tweaks
(numbers +1, True<->False), `return x` -> `return None`, and negation of `if`/`while` conditions.
Runs inside the sandbox (it executes agent-written code). Prints a JSON summary on the last line.
"""
import ast
import copy
import json
import random
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

SWAP_BIN = {ast.Add: ast.Sub, ast.Sub: ast.Add, ast.Mult: ast.Div, ast.Div: ast.Mult, ast.FloorDiv: ast.Div,
            ast.Mod: ast.Mult}
SWAP_CMP = {ast.Lt: ast.LtE, ast.LtE: ast.Lt, ast.Gt: ast.GtE, ast.GtE: ast.Gt, ast.Eq: ast.NotEq,
            ast.NotEq: ast.Eq, ast.In: ast.NotIn, ast.NotIn: ast.In, ast.Is: ast.IsNot, ast.IsNot: ast.Is}
SWAP_BOOL = {ast.And: ast.Or, ast.Or: ast.And}


def sites(tree):
    """Yield (node_index, kind) for every mutable site, in a stable order."""
    out = []
    for i, n in enumerate(ast.walk(tree)):
        if isinstance(n, ast.BinOp) and type(n.op) in SWAP_BIN: out.append((i, "binop"))
        elif isinstance(n, ast.Compare) and type(n.ops[0]) in SWAP_CMP: out.append((i, "cmp"))
        elif isinstance(n, ast.BoolOp) and type(n.op) in SWAP_BOOL: out.append((i, "bool"))
        elif isinstance(n, ast.Constant) and isinstance(n.value, bool): out.append((i, "bool_const"))
        elif isinstance(n, ast.Constant) and isinstance(n.value, (int, float)) and not isinstance(n.value, bool):
            out.append((i, "num_const"))
        elif isinstance(n, ast.Return) and n.value is not None and not (
                isinstance(n.value, ast.Constant) and n.value.value is None): out.append((i, "return_none"))
        elif isinstance(n, (ast.If, ast.While)): out.append((i, "negate_cond"))
    return out


class Docstrings(ast.NodeVisitor):
    def __init__(self): self.ids = set()
    def generic_visit(self, node):
        body = getattr(node, "body", None)
        if isinstance(body, list) and body and isinstance(body[0], ast.Expr) and isinstance(
                getattr(body[0], "value", None), ast.Constant):
            self.ids.add(id(body[0].value))
        super().generic_visit(node)


def mutate(tree, idx, kind):
    t = copy.deepcopy(tree)
    n = list(ast.walk(t))[idx]
    if kind == "binop": n.op = SWAP_BIN[type(n.op)]()
    elif kind == "cmp": n.ops[0] = SWAP_CMP[type(n.ops[0])]()
    elif kind == "bool": n.op = SWAP_BOOL[type(n.op)]()
    elif kind == "bool_const": n.value = not n.value
    elif kind == "num_const": n.value = n.value + 1
    elif kind == "return_none": n.value = ast.Constant(None)
    elif kind == "negate_cond": n.test = ast.UnaryOp(ast.Not(), n.test)
    return ast.fix_missing_locations(t)


def run_tests(proj: Path, timeout: float) -> str:
    try:
        r = subprocess.run([sys.executable, "-m", "pytest", "-x", "-q", "-p", "no:cacheprovider"], cwd=proj,
                           capture_output=True, text=True, timeout=timeout)
        return "survived" if r.returncode == 0 else "killed"
    except subprocess.TimeoutExpired:
        return "killed(timeout)"


def main():
    args = sys.argv[1:]
    max_n = int(args[args.index("--max") + 1]) if "--max" in args else 400
    timeout = float(args[args.index("--timeout") + 1]) if "--timeout" in args else 60
    pos = [a for i, a in enumerate(args) if not a.startswith("--") and (i == 0 or not args[i - 1].startswith("--"))]
    src_proj, files = Path(pos[0]).resolve(), pos[1:]
    tmp = Path(tempfile.mkdtemp())
    proj = tmp / "p"
    shutil.copytree(src_proj, proj, ignore=shutil.ignore_patterns(".git", "__pycache__", ".pytest_cache", ".venv"))
    base = run_tests(proj, timeout)
    if base != "survived":
        print(json.dumps({"error": "baseline test suite does not pass", "baseline": base})); return
    all_mutants = []
    for f in files:
        tree = ast.parse((proj / f).read_text())
        ds = Docstrings(); ds.visit(tree)
        nodes = list(ast.walk(tree))
        for idx, kind in sites(tree):
            if id(nodes[idx]) in ds.ids: continue
            all_mutants.append((f, idx, kind, getattr(nodes[idx], "lineno", 0)))
    random.Random(0).shuffle(all_mutants)
    sample = sorted(all_mutants[:max_n], key=lambda m: (m[0], m[3]))
    results, survivors = {}, []
    for f, idx, kind, line in sample:
        orig = (proj / f).read_text()
        tree = ast.parse(orig)
        try:
            (proj / f).write_text(ast.unparse(mutate(tree, idx, kind)))
            res = run_tests(proj, timeout)
        finally:
            (proj / f).write_text(orig)
        results[res] = results.get(res, 0) + 1
        if res == "survived": survivors.append(f"{f}:{line} {kind}")
    total = len(sample)
    killed = total - results.get("survived", 0)
    print("\n".join("SURVIVED " + s for s in survivors))
    print(json.dumps({"mutants_total_sites": len(all_mutants), "mutants_run": total, "killed": killed,
                      "survived": results.get("survived", 0), "mutation_score": round(killed / total, 3) if total else None,
                      "by_result": results}))
    shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
