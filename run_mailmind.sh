#!/bin/bash
# Mail Mind: the full weekday run.  /triage (Mail Mind)  ->  ./check_triage.sh (separate checker)  ->  notification
# Started by launchd Mon–Fri 7:30 a.m., or by hand: ./run_mailmind.sh
cd "$(dirname "$0")" || exit 1
export USER="${USER:-$(id -un)}" LOGNAME="${LOGNAME:-$(id -un)}"   # Claude needs these to find its sign-in
export PATH="$HOME/.local/bin:/usr/local/bin:/opt/homebrew/bin:/usr/bin:/bin:/usr/sbin:/sbin"
CLAUDE_BIN="${CLAUDE_BIN:-$(command -v claude || echo "$HOME/.local/bin/claude")}"
export CLAUDE_BIN
ERRLOG="$HOME/Library/Logs/mailmind.log"
mkdir -p "$(dirname "$ERRLOG")"
stamp() { date "+%Y-%m-%d %H:%M:%S"; }

# Only one run at a time.
LOCK="/tmp/mailmind.lock"
if ! mkdir "$LOCK" 2>/dev/null; then echo "$(stamp) another Mail Mind run is in progress; skipped" >> "$ERRLOG"; exit 0; fi
trap 'rmdir "$LOCK" 2>/dev/null' EXIT

stop_run() {   # write a STOPPED summary, let the checker script log it, notify
  printf '\n⚠ STOPPED: %s\n' "$1" > triage.md
  ./check_triage.sh >/dev/null 2>>"$ERRLOG"
  osascript -e "display notification \"⚠ STOPPED: $1\" with title \"Mail Mind\"" 2>/dev/null
  exit 1
}

# The old summary is removed first, so a failed run can never be mistaken for today's.
rm -f triage.md

# 1. Time zone guard: 7:30 must mean 7:30 Eastern.
case "$(readlink /etc/localtime)" in
  *America/New_York) ;;
  *) stop_run "Mac time zone is not Eastern ($(readlink /etc/localtime))" ;;
esac

# 2. Wait up to 2 minutes for the network (Wi-Fi may be slow after waking up).
for i in $(seq 1 24); do
  curl -sI --max-time 5 https://mail.google.com >/dev/null 2>&1 && break
  [ "$i" -eq 24 ] && stop_run "no internet connection after 2 minutes"
  sleep 5
done

# 2b. Load the Gmail connector: wait up to 10 minutes until Claude reports it "Connected"
#     (right after the Mac wakes up it may not be ready yet). Checks status only; reads no email.
for i in $(seq 1 20); do
  "$CLAUDE_BIN" mcp list 2>/dev/null | grep -q '^claude.ai Gmail:.*Connected' && break
  [ "$i" -eq 20 ] && stop_run "Gmail connector did not load after 10 minutes"
  echo "$(stamp) Gmail connector not ready (try $i/20), waiting 30 s" >> "$ERRLOG"
  sleep 30
done

# 3. Mail Mind. Rule files are hard-blocked for this run; nothing is saved to disk except triage.md.
run_mail_mind() {
  "$CLAUDE_BIN" -p --model claude-sonnet-5-5 --no-session-persistence \
    --disallowedTools "Edit(./CLAUDE.md)" "Edit(./contacts.csv)" "Edit(./corrections.csv)" "Edit(./rubric.md)" \
                      "Edit(./examples/**)" "Edit(./deadlines.py)" "Edit(./deadlines.csv)" "Edit(./log.md)" \
                      "Edit(./.claude/**)" "Edit(./checker/**)" "Edit(./*.sh)" "Edit(./runs/**)" \
                      WebFetch WebSearch \
    -- "Do today's weekday run as described in CLAUDE.md." \
    < /dev/null > /dev/null 2>> "$ERRLOG"
  echo "$(stamp) mail mind exit code $?" >> "$ERRLOG"
}
run_mail_mind

# 3b. If Mail Mind stopped because Gmail failed, wait 15 minutes and try once more.
#     (Only for Gmail problems: a missing file or other stop is not retried.)
if sed -n '1,3p' triage.md 2>/dev/null | grep -q '⚠ STOPPED' && sed -n '1,3p' triage.md | grep -qi 'gmail'; then
  echo "$(stamp) Gmail failed; retrying Mail Mind once in 15 minutes" >> "$ERRLOG"
  sleep 900
  rm -f triage.md
  run_mail_mind
fi

# 4. The separate, read-only checker writes line 1 of triage.md and the log.md line.
VERDICT=$(./check_triage.sh 2>> "$ERRLOG")

# 5. Notification.
URGENT=$(awk '/^## 🔴 Urgent/{u=1;next} /^## /{u=0} u && /^### /{n++} END{print n+0}' triage.md 2>/dev/null)
DRAFTS=$(grep -oE 'drafts saved: [0-9]+' triage.md 2>/dev/null | tail -1 | grep -oE '[0-9]+')
case "$VERDICT" in ✅*) V="✅ CONFIRMED";; ⚠*) V="⚠ STOPPED";; *) V="❌ NOT CONFIRMED";; esac
osascript -e "display notification \"${URGENT:-0} urgent · ${DRAFTS:-0} drafts · $V\" with title \"Mail Mind\"" 2>/dev/null
echo "$VERDICT"
