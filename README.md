# codex-council

Claude Code plugin that brings in **OpenAI Codex** as a second engineer. Claude briefs
one or more Codex workers on your current task, they investigate, test, research or
build on their own, and Claude weighs their evidence and gives you one answer.

![How a council works: you ask Claude; Claude, deciding within your instructions, has the runner freeze a snapshot of your project; each Codex worker works on its own copy by default, or on its own Git worktree, and edits your live files only when you ask; replies and evidence go to the run folder, which keeps them and the snapshot across restarts; Claude reads the results and answers you.](docs/diagrams/overview.svg)

## Requirements

| Component | Supported |
|---|---|
| Claude Code | 2.1.x, with plugin skills |
| Codex CLI | codex-cli 0.170 or later, signed in |
| Python | 3.12 or later, on macOS or Linux |

## Install

```zsh
claude plugins marketplace add ehzawad/codex-council
claude plugins install codex-council@codex-council
```

Start a new Claude Code session afterwards.

## Use

Run `/codex-council:codex-council`, or ask for a "codex council" in your own words:

> Use codex council to find out why the nightly export writes duplicates.

You can name a model, an effort level, the number of workers and what each should look
at. Without that, Claude decides. Claude may also offer or use a council when it could
clearly change the next decision; no hook or timer starts one.

![One council, step by step: a sequence diagram across You, Claude, the runner with its run folder, and the Codex workers. You ask; Claude has the runner create a new run folder, writes the brief into it and has the runner snapshot the files and store a copy per worker by default; Claude checks, then starts; the runner starts each worker on its own copy, or on a Git worktree, or, if you ask, on your live files, and each replies with evidence, which the runner saves to the run folder; Claude reads the results, checks freshness with the runner, weighs the evidence, and answers you.](docs/diagrams/council-sequence.svg)

Each worker gives every claim in the brief a verdict (holds, fails or not settled), says
what it checked, and ends with ready, blocked or failed. That is its own report: Claude
checks it before relying on it, and never applies a change automatically.

## What a worker may do

![What a worker may do, in two groups. Claude may choose: read only on a private copy of your files, which is the default; tests and experiments, whose writes stay in the private copy; and web search, which gives the worker's commands no network. Only if you say yes: its own Git worktree on a new branch, network for its commands, your live files, and full access without a sandbox and with Codex's own tools.](docs/diagrams/access.svg)

- **Web search** is Codex's cached search and is off unless Claude turns it on for a
  worker. If your Codex configuration disables web search, the run is refused.
- **Worktree** results arrive on a branch named `codex-council/<run>/<role>`.
- **Fast mode** is used only when you ask for it, and costs more usage. With a continued
  thread it needs a named model.
- Your Codex configuration and Claude's own model settings are never edited.
- If the runner cannot confirm a restriction, it refuses to start instead of loosening it.

All fields and limits: [invocation contract](plugins/codex-council/skills/codex-council/references/invocation-contract.md).

## Runs

![Life of a run: a state machine. Claude asks for a new run (Created); it becomes Snapshot taken once Claude writes the brief and the runner freezes your files. A failed check needs a fix (model, effort or selection), or the run is left for a new one; a passing check makes it Checked, and start makes it Running. It ends Finished when the workers finish or the runner fails, Stopped when cancelled or shut down cleanly, or Runner gone when the runner is killed or the power is lost. A run is removed only when you prune old runs (30 days by default), whether it ended or was left unstarted.](docs/diagrams/run-lifecycle.svg)

Every run keeps its brief, snapshot, replies, raw logs and result in a private folder under
`~/.local/state/codex-council/runs/` (or `$XDG_STATE_HOME/codex-council/runs/`). A started
run keeps working, and using your Codex quota, until it ends or is cancelled.

Runs are never removed automatically. Ask Claude to prune old council runs; it lists them
first and deletes only when you say so. Branches are always kept.

| Setting | Default | Meaning |
|---|---|---|
| `CODEX_COUNCIL_MAX_PARALLEL` | 6 | Workers running at the same time. |
| `CODEX_COUNCIL_STALL_SECS` | 1800 | Stop a silent worker after this many seconds; 0 turns it off. |
| `CODEX_COUNCIL_MODEL_ROUTING` | auto | `off` stops Claude from choosing models itself. |
| `CODEX_COUNCIL_SESSION_KEY` | detected | Names the session that saved threads belong to. |

Recovery, exit codes and pruning rules:
[runtime behavior](plugins/codex-council/skills/codex-council/references/runtime-behavior.md).

## Continued threads

![Fresh or continued thread: an activity diagram. Without a request to continue, the default, a worker starts a fresh thread. When asked, it continues a thread saved for the same project, task, session and role, or starts fresh if there is none. If Codex no longer has the saved thread, the worker starts fresh and warns that earlier turns are lost when repeating is safe; otherwise it stops, keeping the thread so what it did can be checked first.](docs/diagrams/continuity.svg)

A continued thread keeps the model it last ran on unless a model is named.

## Good to know

- **Unattended sessions.** The skill pre-approves only its runner commands, and that
  approval does not carry into later turns. The skill does not pre-approve Write. In a
  `dontAsk` session, allow `Skill(codex-council:codex-council)`, the runner command, and
  Write in the runs folder.
- **Not a security boundary.** A copy keeps workers off your files, but Codex can still read
  other files on your machine. Use trusted inputs.
- **Left out of a copy.** Credential, configuration and agent-instruction files, ignored
  files and Git history. This is not a secret scan. Raw logs can hold sensitive output.
- **Outdated answers.** Claude checks whether your files changed since the snapshot before
  using a result.

How it works inside: [DESIGN.md](DESIGN.md).

## Testing

```zsh
python3 -m unittest discover -s tests -p 'test_*.py'
uvx --from 'ruff==0.15.21' ruff check .
claude plugin validate plugins/codex-council
python3 docs/diagrams/generate.py --check
```

These use a fake Codex and no account. Two more suites run your signed-in Codex and use
real quota:

```zsh
CODEX_COUNCIL_LIVE_TESTS=1 python3 -m unittest tests.test_live_codex -v
CODEX_COUNCIL_LIVE_WORKFLOW=1 python3 -m unittest discover -s tests -p 'test_live_workflow.py' -v
```

To try a checkout without installing it: `claude --plugin-dir ./plugins/codex-council`.

## License

[MIT](LICENSE)
