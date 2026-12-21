#!/bin/bash
# jetsam: hint the model (once per verb group per session) when it runs a raw
# git/gh WRITE step that a jetsam verb covers. Reads are never hinted, and
# neither is any form the verb does not cover: a wrong hint is worse than none.
# Output: PreToolUse additionalContext on stdout. stderr at exit 0 never reaches
# the model. No permissionDecision, so the command runs as before.
# The command is only read as text: nothing from it is run or copied out.
INPUT=$(cat)
COMMAND=$(printf '%s' "$INPUT" | jq -r '.tool_input.command // empty')
[[ $COMMAND == *git* || $COMMAND == *"gh "* ]] || exit 0
SID=$(printf '%s' "$INPUT" | jq -r '.session_id // "nosession"')
CWD=$(printf '%s' "$INPUT" | jq -r '.cwd // empty')

# One simple command per line: join continuations, drop heredoc bodies, replace
# quoted text and comments with Q, drop redirections, split on ; & | ( ).
SEGMENTS=$(printf '%s' "$INPUT" | jq -r '.tool_input.command // empty
  | gsub("\\\\\n"; " ")
  | gsub("<<<"; " ")
  | gsub("<<-?[ \t]*[\"\u0027]?(?<d>[A-Za-z_][A-Za-z0-9_]*)[\"\u0027]?(?<rest>[^\n]*)\n([\\s\\S]*?\n)??[ \t]*\\k<d>(?=\n|$)"; " Q\(.rest)")
  | gsub("\u0027[^\u0027]*\u0027|\"(\\\\[\\s\\S]|[^\"\\\\])*\"|(?<![^ \t\n;&|])#[^\n]*"; "Q")
  | gsub("[0-9]*[<>]+&?[ \t]*[^ \t\n;&|()<>]*"; " ")
  | gsub("[;&|()`]"; "\n")')

STATE="${TMPDIR:-/tmp}/jetsam-warn-${SID//[^A-Za-z0-9_-]/_}"
MOVED=   # set by cd or git -C: the hook no longer knows the repo

# sync pushes the current branch to origin and takes none of push's other forms.
push_covered() {
  local a pos=()
  for a in "$@"; do
    case "$a" in
      -u|--set-upstream|-q|--quiet|-v|--verbose|--progress) ;;
      -*) return 1 ;;
      *) pos+=("$a") ;;
    esac
  done
  (( ${#pos[@]} <= 2 )) || return 1
  [[ ${pos[0]:-origin} == origin ]] || return 1
  [[ ${pos[1]:-HEAD} == HEAD ]] && return 0
  [[ -z $MOVED && -n $CWD ]] &&
    [[ ${pos[1]} == "$(git -C "$CWD" symbolic-ref --short -q HEAD 2>/dev/null)" ]]
}

# Create or delete one named tag. No name, or any other flag, is a read or
# something the tag tool cannot do.
tag_covered() {
  local names=0
  while (( $# )); do
    case "$1" in
      -a|--annotate|-d|--delete|--message=*) ;;
      -m|--message) shift ;;
      -*) return 1 ;;
      *) names=$((names + 1)) ;;
    esac
    shift
  done
  (( names == 1 || names == 2 ))
}

while read -r -a W; do
  while [[ ${W[0]} =~ ^[A-Za-z_][A-Za-z0-9_]*= ]]; do W=("${W[@]:1}"); done
  GROUP=
  case "${W[0]}" in
    cd) MOVED=1 ;;
    git)
      i=1
      while [[ ${W[i]} == -* ]]; do
        case "${W[i]}" in
          -C|--git-dir|--work-tree) MOVED=1; i=$((i + 2)) ;;
          -c) i=$((i + 2)) ;;
          *) i=$((i + 1)) ;;
        esac
      done
      ARGS=("${W[@]:i+1}")
      case "${W[i]}" in
        commit)
          case " ${ARGS[*]} " in
            *" --amend "*|*" --fixup"*|*" --squash"*|*" --no-verify "*|*" -n "*) ;;
            *" --dry-run "*|*" --allow-empty"*|*" -p "*|*" --patch "*) ;;
            *) GROUP=commit
               MSG="Use jetsam save for commits: it stages every modified tracked file unless you pass files=. Pass cwd= for another repo; confirm the plan." ;;
          esac ;;
        push)
          push_covered "${ARGS[@]}" && GROUP=push &&
            MSG="Use jetsam sync to push the current branch: it fetches and integrates first. Pass cwd= for another repo; confirm the plan." ;;
        tag)
          tag_covered "${ARGS[@]}" && GROUP=tag &&
            MSG="Use the jetsam tag tool (action=create or delete; pass cwd= for another repo), then confirm the plan." ;;
      esac ;;
    gh)
      if [[ "${W[1]} ${W[2]}" == "pr create" ]]; then
        case " ${W[*]:3} " in
          *" --repo"*|*" -R "*|*" --head"*|*" -H "*|*" --web "*|*" -w "*|*" --dry-run "*) ;;
          *) GROUP=prcreate
             MSG="jetsam ship commits, pushes, opens a PR; it stages every modified tracked file unless you pass files=. Accepts cwd=, not a PR body." ;;
        esac
      fi ;;
  esac
  [[ -n $GROUP ]] || continue
  grep -qx "$GROUP" "$STATE" 2>/dev/null && continue
  echo "$GROUP" >> "$STATE"
  jq -nc --arg m "$MSG" '{hookSpecificOutput:{hookEventName:"PreToolUse",additionalContext:$m}}'
  break
done <<< "$SEGMENTS"
exit 0
