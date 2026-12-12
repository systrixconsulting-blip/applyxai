"""One-shot ClamAV smoke: clean pass + EICAR reject. Run on API host with venv."""
from backend.app.core.errors import AppError
from backend.app.services.resume_malware_scan import scan_resume_bytes

scan_resume_bytes(b"%PDF-1.4 clean resume bytes for scan test\n")
print("clean: OK")

eicar = b"X5O!P%@AP[4\\PZX54(P^)7CC)7}$EICAR-STANDARD-ANTIVIRUS-TEST-FILE!$H+H*"
try:
    scan_resume_bytes(eicar)
    print("eicar: UNEXPECTED_PASS")
    raise SystemExit(1)
except AppError as exc:
    print(f"eicar: blocked code={exc.code}")
    if exc.code != "MALWARE_DETECTED":
        raise SystemExit(2)
print("clamav_smoke: OK")
