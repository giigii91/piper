"""Functions whose return statements mix tuples of different lengths with non-tuples (shape depends on arguments)."""
import ast, sys
from pathlib import Path

def shapes(function):
    found = []
    for node in ast.walk(function):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)) and node is not function:
            continue
        if isinstance(node, ast.Return):
            value = node.value
            if value is None or (isinstance(value, ast.Constant) and value.value is None):
                found.append(("None", node.lineno))
            elif isinstance(value, ast.Tuple):
                found.append((f"tuple{len(value.elts)}", node.lineno))
            elif isinstance(value, ast.IfExp) and (isinstance(value.body, ast.Tuple) != isinstance(value.orelse, ast.Tuple)):
                found.append(("mixed-ifexp", node.lineno))
            else:
                found.append(("value", node.lineno))
    return found

def own_returns(function):
    # returns belonging to this function only (exclude nested defs)
    result = []
    stack = list(ast.iter_child_nodes(function))
    while stack:
        node = stack.pop()
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)):
            continue
        if isinstance(node, ast.Return):
            result.append(node)
        stack.extend(ast.iter_child_nodes(node))
    return result

for path in sorted(Path(sys.argv[1]).glob("*.py")):
    tree = ast.parse(path.read_text(encoding="utf-8"))
    for function in ast.walk(tree):
        if not isinstance(function, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        kinds = set()
        lines = []
        for node in own_returns(function):
            value = node.value
            if value is None or (isinstance(value, ast.Constant) and value.value is None):
                kind = "None"
            elif isinstance(value, ast.Tuple):
                kind = f"tuple{len(value.elts)}"
            elif isinstance(value, ast.IfExp) and (isinstance(value.body, ast.Tuple) != isinstance(value.orelse, ast.Tuple)):
                kind = "mixed-ifexp"
            else:
                kind = "value"
            kinds.add(kind); lines.append(f"{kind}@{node.lineno}")
        tuples = {k for k in kinds if k.startswith("tuple")}
        if "mixed-ifexp" in kinds or len(tuples) > 1 or (tuples and "value" in kinds):
            print(f"{path.name}:{function.lineno} {function.name}: {', '.join(lines)}")
