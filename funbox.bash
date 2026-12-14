# ★ Funbox terminal ★  (sourced from ~/.bashrc; delete that line to turn it off)
[[ $- == *i* ]] || return

FUNBOX_APP="$HOME/.funbox/app"
alias fun='python3 "$FUNBOX_APP/fun.py"'

# --- mascot greeting (only in the first shell level, not in nested shells/IDEs that ask)
if [[ -z "$FUNBOX_QUIET" && "$SHLVL" -le 2 ]]; then
  python3 "$FUNBOX_APP/fun.py" greet 2>/dev/null
fi

# --- git commits earn XP
git() {
  command git "$@"
  local rc=$?
  if [[ $rc -eq 0 && "$1" == "commit" ]]; then
    python3 "$FUNBOX_APP/fun.py" _commit 2>/dev/null
  fi
  return $rc
}

# --- combo counter: repeat ls/cd/clear/pwd/git status and get silly praise
__funbox_last=""
__funbox_combo=0
__funbox_histnum=""
__funbox_prompt() {
  local rc=$?
  local entry num cmd word
  entry=$(HISTTIMEFORMAT= builtin history 1)
  num=$(sed -E 's/^ *([0-9]+).*/\1/' <<<"$entry")
  cmd=$(sed -E 's/^ *[0-9]+\*? *//' <<<"$entry")
  word=${cmd%% *}
  if [[ -n "$num" && "$num" != "$__funbox_histnum" ]]; then
    __funbox_histnum=$num
    __funbox_react "$rc" "$cmd"
    case "$word" in
      ls|ll|la|cd|clear|pwd|git)
        if [[ "$word" == "$__funbox_last" ]]; then
          ((__funbox_combo++))
        else
          __funbox_combo=1
        fi ;;
      *) __funbox_combo=0 ;;
    esac
    __funbox_last=$word
    local c=$__funbox_combo
    if (( c == 3 )); then
      printf '\e[1;38;5;220m  💥 %s COMBO x3!\e[0m\n' "$word"
    elif (( c == 5 )); then
      printf '\e[1;38;5;208m  🔥 SUPER %s COMBO x5!! Are you lost? 🗺️\e[0m\n' "${word^^}"
    elif (( c == 8 )); then
      printf '\e[1;38;5;205m  🌈 U L T R A   C O M B O   x8!!! Ricky is impressed.\e[0m\n'
    elif (( c >= 12 && c % 4 == 0 )); then
      printf '\e[1;38;5;51m  👑 LEGENDARY x%d. The %s champion of the world.\e[0m\n' "$c" "$word"
    fi
  fi

  local lvl
  lvl=$(cat "$HOME/.funbox/level" 2>/dev/null || echo 1)
  local mood='✨'
  (( rc != 0 )) && mood='💥'
  local branch
  branch=$(command git symbolic-ref --short HEAD 2>/dev/null)
  [[ -n "$branch" ]] && branch=" \[\e[38;5;141m\]🌿 $branch"
  __funbox_t0=""
  __funbox_armed=1
  PS1="\[\e[1;38;5;205m\]🫧 Lv$lvl \[\e[38;5;51m\]\u \[\e[38;5;220m\]\w$branch \[\e[0m\]$mood\[\e[1;38;5;118m\] ➜ \[\e[0m\]"
  return $rc
}
# --- terminal reactions: Ricky notices failed commands and long jobs finishing
__funbox_t0=""
__funbox_armed=""
__funbox_last_fail=-1000
__funbox_preexec() {
  [[ -n "$__funbox_armed" ]] || return
  [[ "$PROMPT_COMMAND" == *"$BASH_COMMAND"* ]] && return
  __funbox_armed=""
  __funbox_t0=$SECONDS
}
__funbox_react() {
  local rc=$1 cmd=$2
  [[ -n "$__funbox_t0" ]] || return
  local dur=$((SECONDS - __funbox_t0))
  __funbox_t0=""
  if (( dur >= 60 )); then
    printf '\e[38;5;118m  ⏱️  done in %dm %02ds\e[0m\n' $((dur / 60)) $((dur % 60))
    (curl -s -m 1 -X POST -H "X-Funbox-Token: $(cat "${FUNBOX_HOME:-$HOME/.funbox}/secrets/api.token" 2>/dev/null)" http://127.0.0.1:7777/api/react/long_done >/dev/null 2>&1 &)
    command -v notify-send >/dev/null &&
      notify-send -a Funbox -i utilities-terminal "$([[ $rc == 0 ]] && echo ✅ || echo ❌) Finished: ${cmd:0:60}" \
        "Took $((dur / 60))m $((dur % 60))s" 2>/dev/null
  elif (( rc != 0 && rc != 130 && rc != 148 && SECONDS - __funbox_last_fail > 120 )); then
    __funbox_last_fail=$SECONDS
    (curl -s -m 1 -X POST -H "X-Funbox-Token: $(cat "${FUNBOX_HOME:-$HOME/.funbox}/secrets/api.token" 2>/dev/null)" http://127.0.0.1:7777/api/react/cmd_fail >/dev/null 2>&1 &)
  fi
}
trap '__funbox_preexec' DEBUG
PROMPT_COMMAND="__funbox_prompt${PROMPT_COMMAND:+; $PROMPT_COMMAND}"
