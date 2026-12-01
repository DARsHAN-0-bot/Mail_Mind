#!/bin/bash
# Mail Mind guard 1: record every tool Mail Mind TRIES to use (names + times only, never content).
# Runs before each tool call (PreToolUse). It never blocks anything.
DIR="${CLAUDE_PROJECT_DIR:-$(pwd)}/runs"
mkdir -p "$DIR"
/usr/bin/python3 -c '
import json, sys, time, datetime
try:
    d = json.load(sys.stdin)
except Exception:
    d = {}
now = time.time()
iso = datetime.datetime.now().astimezone().isoformat(timespec="seconds")
day = datetime.date.today().isoformat()
line = "%d %s %s %s\n" % (now, iso, (d.get("session_id") or "-")[:8], d.get("tool_name") or "?")
open(sys.argv[1] + "/" + day + "-tools.txt", "a").write(line)
' "$DIR" 2>/dev/null
exit 0
