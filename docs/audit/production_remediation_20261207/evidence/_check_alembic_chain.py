import re
from pathlib import Path

root = Path("backend/alembic/versions")
revs = []
for p in sorted(root.glob("*.py")):
    t = p.read_text(encoding="utf-8", errors="ignore")
    m_rev = re.search(r"^revision\s*=\s*['\"]([^'\"]+)['\"]", t, re.M)
    m_down = re.search(r"^down_revision\s*=\s*(None|['\"]([^'\"]+)['\"])", t, re.M)
    if not m_rev:
        continue
    down = None if m_down and m_down.group(1) == "None" else (m_down.group(2) if m_down else "?")
    revs.append((m_rev.group(1), down, p.name))

sel = []
for rev, down, name in revs:
    m = re.search(r"_(00(?:5[3-9]|6[0-9]|7[0-4]))_", name)
    if m:
        sel.append((m.group(1), rev, down, name))
sel.sort()
print("count", len(sel))
for row in sel:
    print(row)

all_rev = {r for r, _, _ in revs}
downs = {d for _, d, _ in revs if d}
print("HEADS", sorted(all_rev - downs))
print("orphan_downs", sorted(d for d in downs if d not in all_rev))
