# Splits a command line into simple commands at ; | & ( ) and newlines, and prints the reason to refuse the first one
# that runs the gate, a test task without a filter, tests outside the tasks (when tasks=yes) or a linter. It reads
# words and quotes only: no expansion, no nested shell strings.
function add() { if (word != "") { token[++n] = word; quoted[n] = wasquoted; word = ""; wasquoted = 0 } }
function bare(s) { sub(/^\.\//, "", s); return s }
function refuse(why) { print why; exit }
function check(    i, j, k, m, g, filtered) {
  if (!n) return
  i = 1
  # What runs the command after it: shell words, assignments and wrappers.
  while (i <= n && !quoted[i]) {
    t = token[i]
    if (t ~ /^(then|do|else|if|while|until|!|time|nice|nohup|command|exec|env|sh|bash)$/ || t ~ /^[A-Za-z_][A-Za-z0-9_]*=/ ||
        (i > 1 && token[i - 1] ~ /^(env|nice|timeout)$/ && t ~ /^-/)) { i++; continue }
    if (t == "timeout") {
      for (i++; i <= n && token[i] ~ /^-/; i++) if (token[i] ~ /^(-[sk]|--signal|--kill-after)$/) i++
      i++; continue
    }
    break
  }
  if (i > n || quoted[i]) return
  m = split(gate, g, /[[:space:]]+/)
  for (j = 1; j <= m && bare(token[i + j - 1]) == bare(g[j]); j++) ;
  if (j > m && (i + m > n || token[i + m] ~ /^[0-9]*[<>]/))
    refuse("the gate runs between sessions, and its result and log come with the next prompt. Run the tests your change may affect through a test task with a filter: mise run test:unit -- FILTER.")
  if (token[i] == "mise") {
    j = i + 1
    if (token[j] == "run" || token[j] == "r") j++
    if (token[j] == "ci")
      refuse("the gate runs between sessions, and its result and log come with the next prompt. Run the tests your change may affect through a test task with a filter: mise run test:unit -- FILTER.")
    if (token[j] == "lint")
      refuse("lint is the gate's: it applies the fixes the linter makes by itself and gives the rest as a list with its result. Run no linter.")
    if (token[j] ~ /^test:./) {
      filtered = 0
      for (k = j + 1; k < n; k++) if (token[k] == "--" && token[k + 1] !~ /^[0-9]*[<>]/) filtered = 1
      if (!filtered)
        refuse("the whole suite runs in the gate, between sessions. Give the test task a filter: mise run " token[j] " -- FILTER.")
    }
  }
  if (token[i] == "cargo" && token[i + 1] == "clippy")
    refuse("lint is the gate's: it applies the fixes clippy makes by itself and gives the rest as a list with its result. Run no linter.")
  if (tasks == "yes" && token[i] == "cargo" && (token[i + 1] == "test" || token[i + 1] == "nextest")) {
    for (k = i + 2; k <= n; k++) if (token[k] == "--no-run" && token[i + 1] == "test") return
    refuse("run tests through the project's test tasks, with a filter: mise run test:unit -- FILTER. The whole suite runs in the gate, between sessions.")
  }
}
{
  s = $0 "\n"; quote = ""; word = ""; wasquoted = 0; n = 0
  for (p = 1; p <= length(s); p++) {
    c = substr(s, p, 1)
    if (quote != "") {
      if (c == quote) { quote = ""; continue }
      if (c == "\\" && quote == "\"") { word = word substr(s, ++p, 1); continue }
      word = word c; continue
    }
    if (c == "\047" || c == "\"") { quote = c; wasquoted = 1; continue }
    if (c == "\\") { word = word substr(s, ++p, 1); continue }
    if (c ~ /[;|&()\n]/) { add(); check(); n = 0; continue }
    if (c ~ /[[:space:]]/) { add(); continue }
    if (c == ">" || c == "<") { add(); word = c; add(); continue }
    word = word c
  }
}
