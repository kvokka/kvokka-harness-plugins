# review-guard

A project keeps a short record of what its reviews settled. This plugin checks that an agent has received the
current record before it edits the areas the record covers. Until then a `PreToolUse` hook refuses the whole
edit call and names the file to read.

## Enable for a project

1. [Install and enable](../../README.md#install) `review-guard@kvokka-harness-plugins`. Trust the hooks in Codex.
   The hooks need `python3`.
2. Write the record. Give each finding its evidence, the reason for the outcome and what would warrant
   reopening it. Require a regression test for any invariant the project can check automatically.
3. Commit `.review-guard.json` at the Git root, with paths relative to that root.

   ```json
   {
     "record": "engineering/reviews.md",
     "areas": ["src/parser", "tests/parser"]
   }
   ```

   `record` is a regular Markdown file in the checkout, not a link. `areas` lists the files and directories
   it covers.
4. Link the record from the agent instructions for those areas.

The rule applies to every session with the plugin enabled in that checkout. Without `.review-guard.json`
the hooks stay silent.

## What an agent does

Read the record with Claude's `Read`, or with a single `cat engineering/reviews.md` command in either harness,
before recommending changes or editing. A `PostToolUse` hook sees the read and notes that this agent has the
current text. After a partial read it adds the full text to the agent's context.

- A direct `Edit`, `Write` or `apply_patch` call in an area is refused until that agent has received the record.
  The same holds for an edit of the record itself.
- Reading a covered file first gives a reminder that names the record.
- A change to the record requires another read, by its author too.
- While the record is missing or empty, every edit in the areas is refused. Restore the record in a call that
  edits nothing else.

## What the hooks see

The hooks keep a digest of the delivered record in the plugin's data directory (`CLAUDE_PLUGIN_DATA`), one
small file for each checkout, session and subagent. They do not remove these files.

The hooks check delivery. Reviewers still judge the evidence. Shell writes, generators, remote targets and
edits outside the checkout that contains the tool's working directory are outside their scope.
