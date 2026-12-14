"""Tiny linter: report names a module uses as globals but never defines or imports.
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


bad = 0
for path in sys.argv[1:]:
    src = open(path).read()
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
        print(f"{path}: {sorted(missing)}")
sys.exit(1 if bad else 0)
