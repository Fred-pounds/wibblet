"""Tiny linter, standard library only. For each module it reports:
  - names used as globals but never defined or imported (a typo, or a missing import), and
  - top-level imports that are never used (mark a deliberate one, e.g. for side effects, with `# noqa`).
Usage: python3 tools/check_names.py FILE..."""
import ast
import builtins
import symtable
import sys


def module_names(tree):
    out = set()
    for n in ast.walk(tree):
        if isinstance(n, (ast.Import, ast.ImportFrom)):
            out |= {(a.asname or a.name).split(".")[0] for a in n.names}
    for n in tree.body:
        if isinstance(n, (ast.FunctionDef, ast.ClassDef, ast.AsyncFunctionDef)):
            out.add(n.name)
        for t in getattr(n, "targets", []) + [getattr(n, "target", None)]:
            if t is not None:
                out |= {x.id for x in ast.walk(t) if isinstance(x, ast.Name)}
        if isinstance(n, (ast.For, ast.With, ast.If, ast.Try)):
            out |= {x.id for x in ast.walk(n) if isinstance(x, ast.Name) and isinstance(x.ctx, ast.Store)}
    return out


def walk(tab):
    yield tab
    for c in tab.get_children():
        yield from walk(c)


def unused_imports(tree, src):
    """Top-level imports whose name never appears again in the module."""
    used = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name)}
    used |= {n.value.id for n in ast.walk(tree) if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name)}
    exported = set()
    for n in tree.body:  # names listed in __all__ count as used
        if isinstance(n, ast.Assign) and any(getattr(t, "id", "") == "__all__" for t in n.targets):
            exported |= {e.value for e in getattr(n.value, "elts", []) if isinstance(e, ast.Constant)}
    lines = src.splitlines()
    out = []
    for n in tree.body:
        if not isinstance(n, (ast.Import, ast.ImportFrom)) or "noqa" in lines[n.lineno - 1]:
            continue
        if isinstance(n, ast.ImportFrom) and n.module == "__future__":
            continue
        for a in n.names:
            name = (a.asname or a.name).split(".")[0]
            if name not in used and name not in exported:
                out.append(f"{name} (line {n.lineno})")
    return out


bad = 0
for path in sys.argv[1:]:
    with open(path) as f:
        src = f.read()
    known = module_names(ast.parse(src)) | set(dir(builtins)) | {"__file__", "__name__"}
    top = symtable.symtable(src, path, "exec")
    missing = set()
    for tab in walk(top):
        for s in tab.get_symbols():
            if s.is_referenced() and (s.is_global() or tab is top) and not s.is_assigned() and s.get_name() not in known:
                if tab is top and (s.is_imported() or s.is_assigned()):
                    continue
                missing.add(s.get_name())
    if missing:
        bad += 1
        print(f"{path}: undefined {sorted(missing)}")
    unused = unused_imports(ast.parse(src), src)
    if unused:
        bad += 1
        print(f"{path}: unused imports {unused}")
sys.exit(1 if bad else 0)
