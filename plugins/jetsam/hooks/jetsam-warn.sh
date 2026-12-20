#!/bin/bash
# jetsam: hint the model (once per verb group per session) when it runs a raw
# git/gh WRITE step that a jetsam verb covers. Reads are never hinted.
# Output: PreToolUse additionalContext on stdout. stderr at exit 0 never reaches
# the model. No permissionDecision, so the command runs as before.
INPUT=$(cat)
COMMAND=$(echo "$INPUT" | jq -r '.tool_input.command // empty')
SID=$(echo "$INPUT" | jq -r '.session_id // "nosession"')

case "$COMMAND" in
  "git commit"*) GROUP=commit; VERB="save" ;;
  "git push"*) GROUP=push; VERB="sync" ;;
  "gh pr create"*) GROUP=prcreate; VERB="ship" ;;
  "gh pr merge"*) GROUP=prmerge; VERB="finish" ;;
  "git tag"*) GROUP=tag; VERB="tag" ;;
  *) exit 0 ;;
esac

STATE="${TMPDIR:-/tmp}/jetsam-warn-${SID//[^A-Za-z0-9_-]/_}"
grep -qx "$GROUP" "$STATE" 2>/dev/null && exit 0
echo "$GROUP" >> "$STATE"

MSG="JetSam covers this: use the jetsam $VERB tool instead of raw git/gh (it returns a plan to confirm)."
jq -n --arg m "$MSG" '{hookSpecificOutput:{hookEventName:"PreToolUse",additionalContext:$m}}'
exit 0
