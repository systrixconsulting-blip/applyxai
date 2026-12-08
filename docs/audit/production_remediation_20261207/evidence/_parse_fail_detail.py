import xml.etree.ElementTree as ET

tree = ET.parse("docs/audit/production_remediation_20261207/evidence/r2_backend_full_junit.xml")
want = ("job_discovery", "browser_apply", "job_brief", "celery", "live_interview", "institute_partner")
for tc in tree.iter("testcase"):
    fail = tc.find("failure")
    if fail is None:
        continue
    name = f"{tc.get('classname')}::{tc.get('name')}"
    if not any(w in name for w in want):
        continue
    print("====", name)
    print("MSG:", (fail.get("message") or "")[:600])
    print("BODY:", (fail.text or "")[:2000])
    print()
