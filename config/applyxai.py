'''
ApplyXAI agent run extras (human Q&A patterns, platform AI proxy). Loaded from the run
config JSON section "applyxai" when APPLYXAI_RUN_CONFIG is set.

Prefer platform proxy when SaaS AI is available (set True by automation/run_config.py).
Local LangChain + secrets.py is legacy fallback only when proxy is off.
'''

ai_use_platform_proxy = False
run_id = ""
human_questions = []
ai_policy = {"deny_label_contains": []}
resume_mode = "default"
default_resume_id = ""
sources = ["linkedin"]
switch_after = None
education = []

import config._overrides as _o

_o.apply(__name__, globals())
