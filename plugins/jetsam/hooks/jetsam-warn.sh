#!/bin/bash
# jetsam: hint the model (once per group per session) after it runs one of two
# raw git forms: a plain commit with one message, or a plain push. The whole
# command must match; anything else is silent, because a wrong hint is worse
# than none. Output: PreToolUse additionalContext on stdout. stderr at exit 0
# never reaches the model. No permissionDecision, so the command runs as before.
# The command is only read as text: nothing from it is run or copied out.
LC_ALL=C
INPUT=$(cat)
(( ${#INPUT} <= 32768 )) || exit 0
command -v jetsam >/dev/null 2>&1 || exit 0
COMMAND=$(printf '%s' "$INPUT" | jq -r '.tool_input.command | strings' 2>/dev/null) || exit 0
[[ $COMMAND == git\ * || $COMMAND == cd\ * || $COMMAND == " "* ]] || exit 0
[[ $COMMAND != *$'\n'* && $COMMAND != *'$('* && $COMMAND != *'`'* && $COMMAND != *'<<'* ]] || exit 0

W='[A-Za-z0-9_./~@%+=:,-]+'
AND='[[:space:]]*&&[[:space:]]*'
MSG="'[^']*'|\"[^\"\$\`\\\\!]*\"|$W"
CD="cd[[:space:]]+($W)$AND"
ADD="(git add([[:space:]]+$W)+$AND)?"
COMMIT="git commit[[:space:]]+((-m|-am|--message)[[:space:]]+($MSG)|--message=($MSG))"
PUSH="git push([[:space:]]+(origin[[:space:]]+HEAD|-u[[:space:]]+origin[[:space:]]+($W)))?"
GROUP=
DIR=
if [[ $COMMAND =~ ^[[:space:]]*($CD)?$ADD$COMMIT($AND$PUSH)?[[:space:]]*$ ]]; then
  GROUP=commit
elif [[ $COMMAND =~ ^[[:space:]]*($CD)?$PUSH[[:space:]]*$ ]]; then
  GROUP=push
fi
[[ -n $GROUP ]] || exit 0

# BRANCH is hinted only when it is the current one. A cd target is read from
# the same text; a leading - or ~ is not a folder we can resolve: silent.
if [[ $COMMAND =~ git[[:space:]]push[[:space:]]+-u[[:space:]]+origin[[:space:]]+($W)[[:space:]]*$ ]]; then
  BRANCH=${BASH_REMATCH[1]}
  CWD=$(printf '%s' "$INPUT" | jq -r '.cwd // empty' 2>/dev/null)
  if [[ $COMMAND =~ ^[[:space:]]*cd[[:space:]]+($W)[[:space:]]*\&\& ]]; then
    DIR=${BASH_REMATCH[1]}
    [[ $DIR != -* && $DIR != "~"* ]] || exit 0
    [[ $DIR == /* ]] || DIR="$CWD/$DIR"
    CWD=$DIR
  fi
  [[ -n $CWD && $BRANCH != -* ]] || exit 0
  [[ $BRANCH == "$(git -C "$CWD" symbolic-ref --short -q HEAD 2>/dev/null)" ]] || exit 0
fi

SID=$(printf '%s' "$INPUT" | jq -r '.session_id // "nosession" | tostring' 2>/dev/null)
STATE="${TMPDIR:-/tmp}/jetsam-warn-${SID//[^A-Za-z0-9_-]/_}"
grep -qx "$GROUP" "$STATE" 2>/dev/null && exit 0
echo "$GROUP" >> "$STATE" 2>/dev/null
MSG_TEXT="For the next commit and push, one call: jetsam ship -m '<message>' --include '<file>' --no-pr --execute (commits only named files). A name with [ * ? is a glob: use jetsam save -m '<message>' --execute '<file>', then git push."
jq -nc --arg m "$MSG_TEXT" '{hookSpecificOutput:{hookEventName:"PreToolUse",additionalContext:$m}}'
exit 0
