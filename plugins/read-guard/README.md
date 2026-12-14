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

   `read` is the text file an agent must have received. `edit` lists the files and directories whose direct
   edits need it. A relative path starts at the directory of the file that holds the rule. When several rules
   cover a path, an agent needs the file of each.
3. Put the array where its rules belong. Both places apply together; with neither, the hooks stay silent.
   - **In a project:** commit it as `.read-guard.json` at the Git root. The rules hold for every session with
     the plugin enabled in a checkout of the project. Here `read` must be a regular file inside the checkout,
     not a link and not under `.git`: a project can point agents only at its own files.
   - **With the caller:** save it to a file of your own and put that file's absolute path in the environment
     variable `READ_GUARD_CONFIG` of the sessions it is for: the shell that starts the harness, the `env` of
     Claude's settings, the `environment` of a T3 provider instance. The rules hold in every project those
     sessions work in, and their paths may lie anywhere.
4. Name each file in the agent instructions for the paths it covers. The hooks stop an agent that skipped it.

A rules file that does not parse, or a `READ_GUARD_CONFIG` that names no file, makes the hook fail with Python's
error. That is not a refusal: fix the file first.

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
