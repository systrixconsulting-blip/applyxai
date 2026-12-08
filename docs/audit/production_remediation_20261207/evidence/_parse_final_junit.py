import xml.etree.ElementTree as ET
from pathlib import Path

p = Path(__file__).with_name("r2_backend_full_final_junit.xml")
print("exists", p.exists(), "size", p.stat().st_size if p.exists() else 0)
if not p.exists():
    raise SystemExit(1)
ts = ET.parse(p).getroot().find("testsuite")
print(ts.attrib)
fails = []
for c in ts.findall("testcase"):
    f = c.find("failure")
    e = c.find("error")
    node = f if f is not None else e
    if node is not None:
        msg = (node.get("message") or "")[:220].replace("\n", " ")
        fails.append(f"{c.get('classname')}::{c.get('name')} :: {msg}")
print("fail_count", len(fails))
print("\n".join(fails))
