# read-guard

Some files must be read before a change: the schema before a migration, the record of what reviews settled before
the code they covered. A rule names such a file and the paths it covers. Until an agent has received the file's
current text, a `PreToolUse` hook refuses that agent's direct edits of those paths and names the file to read.

## Give it rules

1. [Install and enable](../../README.md#install) `read-guard@kvokka-harness-plugins`. Trust the hooks in Codex.
   The hooks need `python3`.
2. Write the rules as a JSON array.

   ```json
   [
     { "read": "engineering/reviews.md", "edit": ["src/parser", "tests/parser"] },
     { "read": "db/schema.sql", "edit": ["db/migrations"] }
   ]
   ```

   `read` names a text file. Each `edit` entry names a file or directory, or matches a path by glob.
   A literal directory covers everything below it. In a glob, `*` stays within one component and `**`
   as a whole component matches zero or more directories. For example, `docs/*.md` covers files
   directly in `docs` and `docs/**/*.md` includes subdirectories. Patterns apply to new files too.
3. Put the array where its rules belong. All sources apply together. Without rules, the hooks stay silent.
   - **In a project:** commit it as `.read-guard.json` at the Git root. The rules hold for every session with
     the plugin enabled in a checkout of the project. Both paths start at the Git root. Use a regular file
     for the configuration and a relative path to another regular file in the checkout for `read`.
     Neither may use links, `..` or the contents of `.git`.
   - **With the caller:** save it to a file of your own and put that file's absolute path in the environment
     variable `READ_GUARD_CONFIG` of the sessions it is for: the shell that starts the harness, the `env` of
     Claude's settings, the `environment` of a T3 provider instance. The rules hold in every project those
     sessions work in. Paths may lie anywhere. Relative paths start at the configuration file's directory.
   - **In a plugin:** [register the plugin's documents](#register-plugin-documents) for the session.
4. Name each file in the agent instructions for the paths it covers. The hooks stop an agent that skipped it.

A rules file that does not parse, or a `READ_GUARD_CONFIG` that names no file, makes the hook fail with Python's
error. That is not a refusal: fix the file first.

## Register plugin documents

A plugin can require agents to read a file it ships before editing matching project paths.
Publish the same rules from its `SessionStart` and `SubagentStart` hooks so each session ID gets them.
A publisher supplies this JSON object, with `root` set to its own absolute, resolved installation directory.

```json
{
  "root": "<resolved plugin root>",
  "rules": [{"read": "guides/schema.md", "edit": ["db/migrations", "**/*.sql"]}]
}
```

Resolve `read` from the plugin root and `edit` from the Git root of the tool's working directory.
Use relative paths without `..`. Documents must be regular files, with no symlinks or `.git` in their paths.
Keep registration data under the publisher's control. Project settings cannot select files in another plugin.

Write one `<plugin-name>.json` file per publisher under
`<temporary directory>/read-guard-<uid>/<session hash>/`.
Use Python's `tempfile.gettempdir()`, `os.getuid()` and `hashlib.sha256(session_id.encode()).hexdigest()`.
Skip registration when the event lacks a session ID. Create both subdirectories with mode `0700`. Check
ownership and permissions before use, reject symlinks and atomically replace the file with mode `0600`.
The publisher manages its registration. Replacing the file with an empty rule list withdraws its rules.

Agents sharing a session ID share the rules. Each agent still reads for itself. When multiple rules cover a
path, the agent needs each document. For matching copies in the checkout and a plugin, one read suffices
if both the relative path and the text match.

## What an agent does

Read the file with Claude's `Read`, or with a single `cat <file>` or `cat -- <file>` command in either harness.
A `PostToolUse` hook sees the read and notes that this agent has the current text. After a partial read it adds
the full text to the agent's context, so keep the file short.

- A direct `Edit`, `Write` or `apply_patch` call that touches a covered path is refused until that agent has
  received the file. The same holds for an edit of the file itself.
- Reading a covered file first gives a reminder that names the file to read.
- A change to the file requires another read, by its author too.
- While the file is missing or empty, every covered edit is refused. Restore the file in a call that edits
  nothing else.

## What the hooks store

The hooks keep a digest of the delivered text in the plugin's data directory (`CLAUDE_PLUGIN_DATA`): one small
file for each file read, session and subagent. They never remove these files.

## What the hooks do not check

The hooks check delivery, not what the agent made of the text. These pass unchecked:

- Shell commands that write files, including generators, `mv` and Git, and MCP tools.
- Remote targets.
- Edits in another checkout than the one that contains the tool's working directory, unless a rule of
  `READ_GUARD_CONFIG` covers them: a project's rules are found from the working directory.

A read by any other command (`head`, `cat` of several files, a pipeline) does not count as delivery.
