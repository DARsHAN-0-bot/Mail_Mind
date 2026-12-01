#!/bin/bash
# Mail Mind: delete saved Claude Code sessions for THIS folder (they may contain email text).
#   ./clear_sessions.sh         -> show what would be deleted (deletes nothing)
#   ./clear_sessions.sh --yes   -> delete them
# Never touches: the newest session (the one you're probably in), the memory notes, other projects.
DIR="$HOME/.claude/projects/$(pwd -P | sed 's#[^A-Za-z0-9]#-#g')"
[ -d "$DIR" ] || { echo "No saved sessions for this folder."; exit 0; }
NEWEST=$(ls -t "$DIR"/*.jsonl 2>/dev/null | head -1)
KEEP_ID=$(basename "${NEWEST%.jsonl}")
TARGETS=()
for f in "$DIR"/*.jsonl; do [ -e "$f" ] && [ "$f" != "$NEWEST" ] && TARGETS+=("$f"); done
for d in "$DIR"/*/; do
  n=$(basename "$d")
  [ "$n" = "memory" ] || [ "$n" = "$KEEP_ID" ] && continue
  [[ "$n" =~ ^[0-9a-f]{8}-[0-9a-f]{4}- ]] && TARGETS+=("${d%/}")
done
if [ ${#TARGETS[@]} -eq 0 ]; then echo "Nothing to delete (keeping the current session ${KEEP_ID:0:8})."; exit 0; fi
echo "Keeping the current session: ${KEEP_ID:0:8}"
for t in "${TARGETS[@]}"; do echo "  would delete: $(basename "$t")"; done
if [ "$1" = "--yes" ]; then rm -rf "${TARGETS[@]}" && echo "Deleted ${#TARGETS[@]} item(s)."
else echo "Nothing deleted. Run ./clear_sessions.sh --yes to delete these."; fi
