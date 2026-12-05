import ast, re, sys
from collections import defaultdict, Counter

PATH = sys.argv[1] if len(sys.argv) > 1 else "gomoku_ui.py"
src = open(PATH, encoding="utf-8").read()
tree = ast.parse(src)

defs = defaultdict(list)
for node in tree.body:
    if isinstance(node, ast.FunctionDef):
        defs[node.name].append(node)
    elif isinstance(node, ast.ClassDef):
        for m in node.body:
            if isinstance(m, ast.FunctionDef):
                defs[m.name].append(m)

edges = defaultdict(set)
for name, nodes in defs.items():
    for node in nodes:
        for sub in ast.walk(node):
            if isinstance(sub, ast.Attribute):
                edges[name].add(sub.attr)
            elif isinstance(sub, ast.Name):
                edges[name].add(sub.id)

roots = {"main", "__init__", "run"}
for n in tree.body:
    if not isinstance(n, (ast.FunctionDef, ast.ClassDef)):
        for sub in ast.walk(n):
            if isinstance(sub, ast.Attribute):
                roots.add(sub.attr)

seen, stack = set(), [r for r in roots if r in defs]
while stack:
    cur = stack.pop()
    if cur in seen:
        continue
    seen.add(cur)
    for nxt in edges[cur]:
        if nxt in defs and nxt not in seen:
            stack.append(nxt)

out = []
dead = sorted(n for n in defs if n not in seen)
out.append("=== НЕДОСТИЖИМО (%d) ===" % len(dead))
for n in dead:
    out.append("  %-24s строка %d" % (n, defs[n][0].lineno))

words = Counter(re.findall(r"\b\w+\b", src))
names = set()
for node in ast.walk(tree):
    if isinstance(node, ast.Assign):
        for t in node.targets:
            if isinstance(t, ast.Name) and t.id.isupper():
                names.add(t.id)
            if (isinstance(t, ast.Attribute) and isinstance(t.value, ast.Name)
                    and t.value.id == "self" and t.attr.startswith("F_")):
                names.add(t.attr)
out.append("")
out.append("=== КОНСТАНТЫ/ШРИФТЫ С ОДНИМ УПОМИНАНИЕМ ===")
for n in sorted(names):
    if words[n] <= 1:
        out.append("  " + n)

open("dead_report.txt", "w", encoding="utf-8").write("\n".join(out))
print("OK: dead_report.txt, unreachable =", len(dead))