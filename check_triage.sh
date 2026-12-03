#!/bin/bash
# Mail Mind: run the separate, read-only checker and write ONLY its verdict on line 1 of triage.md.
# Usage:  ./check_triage.sh          (real run: triage.md, Gmail, writes one log.md line)
#         ./check_triage.sh test     (test run: tests/out/triage.md, sample files, no log line)
# Env:    CHECKER_TIMEOUT=seconds (default 900)
cd "$(dirname "$0")" || exit 1
MODE="${1:-real}"
CLAUDE_BIN="${CLAUDE_BIN:-$(command -v claude || echo "$HOME/.local/bin/claude")}"
TIMEOUT="${CHECKER_TIMEOUT:-900}"
if [ "$MODE" = "test" ]; then TRIAGE="tests/out/triage.md"; else MODE="real"; TRIAGE="triage.md"; fi
CHECK_START=$(date +%s)
NOW_HM=$(date +%H:%M)
TMP=$(mktemp -t mailmind_check)
trap 'rm -f "$TMP"' EXIT

GMAIL_READ="mcp__claude_ai_Gmail__search_threads mcp__claude_ai_Gmail__get_thread mcp__claude_ai_Gmail__get_message mcp__claude_ai_Gmail__list_drafts mcp__claude_ai_Gmail__get_draft"
if [ "$MODE" = "test" ]; then ALLOWED="Read Grep Glob"; else ALLOWED="Read Grep Glob ToolSearch $GMAIL_READ"; fi
DENIED="Write Edit NotebookEdit Bash Task Agent WebFetch WebSearch Skill \
mcp__claude_ai_Gmail__send_message mcp__claude_ai_Gmail__reply mcp__claude_ai_Gmail__forward \
mcp__claude_ai_Gmail__create_draft mcp__claude_ai_Gmail__update_draft mcp__claude_ai_Gmail__delete_draft \
mcp__claude_ai_Gmail__trash_message mcp__claude_ai_Gmail__trash_thread \
mcp__claude_ai_Gmail__label_message mcp__claude_ai_Gmail__label_thread mcp__claude_ai_Gmail__update_message_labels"

if [ ! -f "$TRIAGE" ]; then
  VERDICT_JSON='{"verdict":"NOT CONFIRMED","problems":["triage.md was not written"]}'
  printf '\n' > "$TRIAGE"
elif sed -n '1,3p' "$TRIAGE" | grep -q '⚠ STOPPED'; then
  VERDICT_JSON='STOPPED'
else
  # shellcheck disable=SC2086
  "$CLAUDE_BIN" -p --model claude-sonnet-5-5 --no-session-persistence \
      --allowedTools $ALLOWED --disallowedTools $DENIED -- \
      "Read checker/CHECKER.md and follow it exactly. mode=$MODE. file=$TRIAGE. check_start=$CHECK_START." \
      < /dev/null > "$TMP" 2>&1 &
  PID=$!
  # Watchdog: stops the checker after $TIMEOUT seconds, and exits within 1 s once the checker ends.
  ( i=0; while [ "$i" -lt "$TIMEOUT" ]; do sleep 1; kill -0 "$PID" 2>/dev/null || exit 0; i=$((i+1)); done
    kill "$PID" 2>/dev/null ) >/dev/null 2>&1 & WATCH=$!
  wait "$PID" 2>/dev/null; RC=$?
  kill "$WATCH" 2>/dev/null; wait "$WATCH" 2>/dev/null
  VERDICT_JSON=$(grep -E '^\{"verdict"' "$TMP" | tail -1)
  [ "$RC" -ne 0 ] && VERDICT_JSON=""
fi

# Turn the checker's JSON into one line. Anything unexpected => NOT CONFIRMED (fail closed).
LINE=$(/usr/bin/python3 - "$VERDICT_JSON" "$NOW_HM" "$TRIAGE" <<'PY'
import json, re, sys
raw, hm, triage = sys.argv[1], sys.argv[2], sys.argv[3]
if raw == "STOPPED":
    txt = open(triage, encoding="utf-8").read()
    m = re.search(r"⚠ STOPPED:?\s*(.*)", txt)
    print("⚠ STOPPED, not checked: " + (m.group(1).strip() if m else "see below")); sys.exit()
try:
    v = json.loads(raw)
    verdict = v.get("verdict")
    problems = [str(p) for p in (v.get("problems") or [])]
except Exception:
    verdict, problems = None, []
if verdict == "CONFIRMED" and not problems:
    print("✅ CONFIRMED by checker, " + hm)
elif verdict == "NOT CONFIRMED" and problems:
    print("❌ NOT CONFIRMED by checker, %s: %s" % (hm, "; ".join("(%d) %s" % (i + 1, p) for i, p in enumerate(problems))))
else:
    print("❌ NOT CONFIRMED by checker, %s: checker did not finish" % hm)
PY
)

# Put the line on line 1 (replacing an empty line or an old verdict; otherwise insert above).
/usr/bin/python3 - "$TRIAGE" "$LINE" <<'PY'
import sys
path, line = sys.argv[1], sys.argv[2]
lines = open(path, encoding="utf-8").read().split("\n")
first = lines[0].strip() if lines else ""
if first == "" or first.startswith(("✅", "❌", "⚠ STOPPED, not checked")):
    lines[0] = line
else:
    lines.insert(0, line)
open(path, "w", encoding="utf-8").write("\n".join(lines))
PY

# Calendar files for CONFIRMED deadlines (never blocks the check if it fails).
if [ "$MODE" = "test" ]; then CAL_CSV="tests/out/deadlines.csv"; CAL_DIR="tests/out/calendar"
else CAL_CSV="deadlines.csv"; CAL_DIR="calendar"; fi
/usr/bin/python3 make_calendar.py --csv "$CAL_CSV" --dir "$CAL_DIR" --triage "$TRIAGE" \
  >/dev/null 2>>"${HOME}/Library/Logs/mailmind.log" \
  || echo "$(date '+%Y-%m-%d %H:%M:%S') calendar step failed" >> "${HOME}/Library/Logs/mailmind.log"

# One log.md line per real run.
if [ "$MODE" = "real" ]; then
  /usr/bin/python3 - "$TRIAGE" "$LINE" <<'PY' >> log.md
import re, sys, datetime
txt = open(sys.argv[1], encoding="utf-8").read(); line = sys.argv[2]
def grab(pat):
    m = re.search(pat, txt); return m.group(1) if m else "?"
when = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
if line.startswith("⚠"):
    print("%s | %s" % (when, line.replace("⚠ STOPPED, not checked: ", "⚠ STOPPED: ")))
else:
    verdict = "✅ CONFIRMED" if line.startswith("✅") else "❌ NOT CONFIRMED"
    print("%s | read %s | drafts %s | %s | cursor=%s" % (when, grab(r"Total collected:\s*\**\s*(\d+)"),
          grab(r"drafts saved:\s*(\d+)"), verdict, grab(r"cursor:\s*(\d+)")))
PY
  # PDF copy of this run's results in reports/ (never blocks the check if it fails).
  /usr/bin/python3 make_run_pdf.py "$TRIAGE" >/dev/null 2>>"${HOME}/Library/Logs/mailmind.log" \
    || echo "$(date '+%Y-%m-%d %H:%M:%S') PDF report failed" >> "${HOME}/Library/Logs/mailmind.log"

  # Mac notification with the result (every real run: scheduled, ./run_mailmind.sh, or /triage + this script).
  case "$LINE" in
    ⚠*) MSG="${LINE#⚠ STOPPED, not checked: }"; MSG="⚠ STOPPED: ${MSG:0:160}"; SUB="No emails were read" ;;
    *)  READ=$(grep -oE 'Total collected:[^0-9]*[0-9]+' "$TRIAGE" | grep -oE '[0-9]+$' | head -1)
        URGENT=$(awk '/^## 🔴 Urgent/{u=1;next} /^## /{u=0} u && /^### /{n++} END{print n+0}' "$TRIAGE")
        DRAFTS=$(grep -oE 'drafts saved: [0-9]+' "$TRIAGE" | tail -1 | grep -oE '[0-9]+')
        NEWCAL=$(grep -E '^\*\*New calendar reminders:\*\*' "$TRIAGE" | tail -1 | grep -o '\.ics`' | wc -l | tr -d ' ')
        MSG="${READ:-?} emails · ${URGENT:-0} urgent · ${DRAFTS:-0} drafts"
        [ "${NEWCAL:-0}" -gt 0 ] && MSG="$MSG · $NEWCAL new reminders"
        case "$LINE" in ✅*) SUB="✅ CONFIRMED · PDF saved in reports/";; *) SUB="❌ NOT CONFIRMED · open triage.md";; esac ;;
  esac
  osascript -e 'on run argv' -e 'display notification (item 1 of argv) with title "Mail Mind" subtitle (item 2 of argv) sound name "Glass"' \
            -e 'end run' "$MSG" "$SUB" >/dev/null 2>&1
fi
echo "$LINE"
