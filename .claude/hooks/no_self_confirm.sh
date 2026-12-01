#!/bin/bash
# Mail Mind guard 2: Mail Mind may never write the checker's verdict into triage.md,
# and must leave line 1 of triage.md empty. Exit code 2 = the write is blocked.
# Fails safe: if the input can't be parsed, the raw text is still searched for the verdict mark.
/usr/bin/python3 -c '
import json, re, sys
raw = sys.stdin.buffer.read().decode("utf-8", "replace")
mark = re.compile(r"(NOT\s+)?CONFIRMED by checker")
def block(msg):
    print("Blocked: " + msg, file=sys.stderr)
    sys.exit(2)
try:
    d = json.loads(raw, strict=False)
except Exception:
    if "triage.md" in raw and mark.search(raw):
        block("only the separate checker may write the CONFIRMED / NOT CONFIRMED line.")
    sys.exit(0)
ti = d.get("tool_input") or {}
path = str(ti.get("file_path") or ti.get("notebook_path") or "")
if not path.endswith("triage.md"):
    sys.exit(0)
texts = [str(ti.get(k) or "") for k in ("content", "new_string")]
texts += [str(e.get("new_string") or "") for e in (ti.get("edits") or []) if isinstance(e, dict)]
if any(mark.search(t) for t in texts):
    block("only the separate checker may write the CONFIRMED / NOT CONFIRMED line.")
content = ti.get("content")
if isinstance(content, str) and content.split("\n", 1)[0].strip() != "":
    block("line 1 of triage.md must stay empty (it is reserved for the checker).")
sys.exit(0)
'
