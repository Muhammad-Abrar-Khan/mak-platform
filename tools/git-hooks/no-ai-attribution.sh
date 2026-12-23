#!/bin/sh
# commit-msg hook: removes AI attribution lines from the commit message and keeps everything else.
# Human co-authors stay. It never blocks a commit: on any problem the message is left as it was.
# Enable for every repo (git 2.54+): copy this file OUT of the repository first, so that a checked-out branch
# can never change what runs on commit, then in the global git config:
#   [hook "no-ai-attribution"]
#       event = commit-msg
#       command = "[ ! -f ~/.git-hooks/no-ai-attribution.sh ] || sh ~/.git-hooks/no-ai-attribution.sh"
f="$1"
[ -n "$f" ] && [ -f "$f" ] || exit 0
t="$f.noai.$$"

awk '
# The whole name must be a tool name. A part of a name never counts: "Haider" contains "aider".
function tool(s) {
  gsub(/\[bot\]/, "", s); gsub(/^[^a-z0-9]+|[^a-z0-9)]+$/, "", s)
  return s ~ /^(claude([ -](code|ai|opus|sonnet|haiku|fable)[0-9 .:x-]*(\(.*\))?([a-z]+ [0-9.]+)?)?|claude [a-z]+ [0-9.]+|claude [0-9.]+ [a-z]+|claude:.*|(google )?gemini([ -](cli|code( assist)?|[0-9][a-z0-9 .-]*))?|(github )?copilot([ -](chat|cli|agent|swe agent))?|cursor([ -]?(agent|ide|ai))?|chatgpt|(openai )?codex([ -]cli)?|openai|gpt-?[0-9][a-z0-9.-]*|devin[ -]ai[ -]integration|aider( \(.*\)?)?|(google )?antigravity|cline|continue|rovo dev|windsurf|google-labs-jules|(an )?ai( (assistant|agent|tool))?)$/
}
function address(s) {
  return s ~ /<([^>]*[@+.])?([a-z.-]*@anthropic\.com|cursoragent@cursor\.com|copilot@users\.noreply\.github\.com|[a-z-]*@continue\.dev|[a-z-]*@aider\.chat|noreply@openai\.com|codex@openai\.com)>/ || s ~ /(gemini-code-assist|google-labs-jules|devin-ai-integration)\[bot\]/
}
{
  l = tolower($0); sub(/\r$/, "", l)
  if (NR > 1 || l ~ /^[a-z-]+-by[ \t]*:/) {
    if (l ~ /^[ \t]*[a-z-]+-by[ \t]*:/) {
      v = l; sub(/^[^:]*:[ \t]*/, "", v)
      name = v; sub(/[ \t]*<.*$/, "", name)
      person = (name ~ /^(claude|continue|cline|cursor|gemini|codex|devin ai)$/ && v ~ /<.+@.+>/ && v !~ /noreply|@(google|openai|cursor)\.com/)
      if (address(v) || (tool(name) && !person)) next
    }
    if (l ~ /^[^a-z0-9]*(this (commit|change|code) (was|is) )?(generated|created|written|built|made|assisted|authored|co-authored) (with|by|using) /) {
      v = l; sub(/^[^a-z0-9]*(this (commit|change|code) (was|is) )?[a-z-]+ (with|by|using) /, "", v)
      gsub(/\]\([^)]*\)/, "", v); gsub(/\[/, "", v)
      if (tool(v)) next
    }
    if (l ~ /^[ \t]*(claude-)?session[ \t]*:[ \t]*https?:\/\/claude\./ || l ~ /^[ \t]*claude-session[ \t]*:/) next
    if (l ~ /^[ \t]*https?:\/\/claude\.(ai|com)\//) next
  }
  line[++n] = $0
}
END {
  while (n > 0 && line[n] ~ /^[ \t\r]*$/) n--
  for (i = 1; i <= n; i++) print line[i]
}' "$f" > "$t" 2>/dev/null && [ -s "$t" ] && cat "$t" > "$f"
rm -f "$t"

if grep -v '^#' "$f" | grep -qiE 'claude|antigravity|co-authored-by:.*(gemini|copilot)'; then
  echo "note: this commit message still names an AI tool in normal text. Owner rule: do not mention AI tools unless the code itself is about them." >&2
fi
exit 0
