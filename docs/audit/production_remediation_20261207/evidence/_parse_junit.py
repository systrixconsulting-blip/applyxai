import sys
import xml.etree.ElementTree as ET
from collections import Counter

path = sys.argv[1]
root = ET.parse(path).getroot()
fails, errs = [], []
for tc in root.iter("testcase"):
    cls = tc.get("classname") or ""
    name = tc.get("name") or ""
    node = f"{cls}::{name}"
    fail = tc.find("failure")
    err = tc.find("error")
    if fail is not None:
        msg = (fail.get("message") or fail.text or "").splitlines()[0][:200]
        fails.append((node, msg))
    if err is not None:
        msg = (err.get("message") or err.text or "").splitlines()[0][:200]
        errs.append((node, msg))
print("FAILED", len(fails))
print("ERRORS", len(errs))
files = Counter((n.split("::")[0].rsplit(".", 1)[-1] if "::" in n else n) for n, _ in fails + errs)
for k, v in files.most_common(30):
    print(v, k)
print("---FAIL---")
for n, m in fails:
    print(n)
    print(" ", m)
print("---ERR---")
for n, m in errs:
    print(n)
    print(" ", m)
