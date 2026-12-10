# Splits a command line into simple commands at ; | & ( ) and newlines, and prints the reason to refuse the first one
# that runs the gate, a test task without a filter, tests outside the tasks (when tasks=yes) or a linter. It reads
# words and quotes only: no expansion, no nested shell strings.
function add() { if (word != "") { token[++n] = word; quoted[n] = wasquoted; word = ""; wasquoted = 0 } }
function bare(s) { sub(/^\.\//, "", s); if (index(s, top "/") == 1) s = substr(s, length(top) + 2); return s }
function base(s) { sub(/^.*\//, "", s); return s }
function refuse(why) { print why; exit }
function check(    i, j, k, m, g, filtered) {
  if (!n) return
  i = 1
  # What runs the command after it: shell words, assignments and wrappers.
  while (i <= n) {
    t = token[i]; wrapper = base(t)
    if (t ~ /^[A-Za-z_][A-Za-z0-9_]*=/) { i++; continue }
    if (quoted[i]) break
    if (wrapper ~ /^(then|do|else|if|while|until|!|nohup|command|exec|env|sh|bash)$/) { i++; continue }
    if (wrapper == "nice" || wrapper == "time") {
      i++
      while (i <= n && token[i] ~ /^-/) {
        if (token[i] == "-n" || token[i] == "-f" || token[i] == "-o") i++
        i++
      }
      continue
    }
    if (wrapper == "timeout") {
      for (i++; i <= n && token[i] ~ /^-/; i++) if (token[i] ~ /^(-[sk]|--signal|--kill-after)$/) i++
      i++; continue
    }
    if (t == "-i" && i > 1 && token[i - 1] == "env") { i++; continue }
    if (t == "mise" && (token[i + 1] == "exec" || token[i + 1] == "x")) {
      for (j = i + 2; j <= n && token[j] != "--"; j++) ;
      if (j <= n) { i = j + 1; continue }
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
    while (j <= n && token[j] ~ /^-/) j++
    if (token[j] ~ /^ci(:.*)?$/)
      refuse("the gate runs between sessions, and its result and log come with the next prompt. Run the tests your change may affect through a test task with a filter: mise run test:unit -- FILTER.")
    if (token[j] == "lint")
      refuse("lint is the gate's: it applies the fixes the linter makes by itself and gives the rest as a list with its result. Run no linter.")
    if (token[j] ~ /^test:./ && token[j] != "test:e2e" && token[j] != "test:load") {
      filtered = 0
      for (k = j + 1; k < n; k++) if (token[k] == "--" && token[k + 1] !~ /^[0-9]*[<>]/) filtered = 1
      if (!filtered)
        refuse("the whole suite runs in the gate, between sessions. Give the test task a filter: mise run " token[j] " -- FILTER.")
    }
  }
  if (token[i] == "cargo") {
    j = i + 1
    while (j <= n && (token[j] ~ /^-/ || token[j] ~ /^\+/)) j++
    if (token[j] == "clippy")
      refuse("lint is the gate's: it applies the fixes clippy makes by itself and gives the rest as a list with its result. Run no linter.")
    if (tasks == "yes" && (token[j] == "test" || token[j] == "t" || token[j] == "nextest")) {
      for (k = j + 1; k <= n; k++) if (token[k] == "--no-run" && token[j] != "nextest") return
      refuse("run tests through the project's test tasks, with a filter: mise run test:unit -- FILTER. The whole suite runs in the gate, between sessions.")
    }
  }
}
# Accumulate the input so quotes and escaped newlines survive record boundaries.
{ s = s $0 "\n" }
END {
  quote = ""; word = ""; wasquoted = 0; n = 0
  for (p = 1; p <= length(s); p++) {
    c = substr(s, p, 1)
    if (quote != "") {
      if (c == quote) { quote = ""; continue }
      if (c == "\\" && quote == "\"") { word = word substr(s, ++p, 1); continue }
      word = word c; continue
    }
    if (c == "\047" || c == "\"") { quote = c; wasquoted = 1; continue }
    if (c == "\\") { if (substr(s, p + 1, 1) == "\n") p++; else word = word substr(s, ++p, 1); continue }
    if (c == "#" && word == "") { while (p <= length(s) && substr(s, p, 1) != "\n") p++; c = "\n" }
    if (c == "<" || c == ">" || (c == "&" && substr(s, p + 1, 1) == ">")) {
      # A preceding descriptor belongs to the redirection, not the command.
      if (word ~ /^[0-9]+$/) { word = ""; wasquoted = 0 } else add()
      if (c == "&") { p++; c = ">" }
      heredoc = (c == "<" && substr(s, p + 1, 1) == "<")
      if (substr(s, p + 1, 1) == c) p++
      strip = heredoc && substr(s, p + 1, 1) == "-"
      if (strip) p++
      if (substr(s, p + 1, 1) == "&") p++
      while (substr(s, p + 1, 1) ~ /[ \t]/) p++
      q = ""; target = ""
      while (p < length(s)) {
        d = substr(s, p + 1, 1)
        if (q == "" && d ~ /[ \t\n;|&()<>]/) break
        p++
        if (q == "" && (d == "\047" || d == "\"")) { q = d; continue }
        if (d == q) { q = ""; continue }
        target = target d
      }
      if (heredoc) { delimiter[++docs] = target; tabs[docs] = strip }
      continue
    }
    if (c ~ /[;|&(){}\n]/) {
      add(); check(); for (j = 1; j <= n; j++) { delete token[j]; delete quoted[j] }; n = 0
      if (c == "\n" && docs) {
        for (h = 1; h <= docs; h++) {
          while (p < length(s)) {
            line = ""
            while (++p <= length(s) && substr(s, p, 1) != "\n") line = line substr(s, p, 1)
            if (tabs[h]) sub(/^\t+/, "", line)
            if (line == delimiter[h]) break
          }
        }
        docs = 0
      }
      continue
    }
    if (c ~ /[[:space:]]/) { add(); continue }
    word = word c
  }
}
