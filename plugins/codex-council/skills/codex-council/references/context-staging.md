# Context at an invocation boundary

A fresh invocation may occur after one turn, ten turns, or a material tool result.
No turn counter determines usefulness. Capture the current decision and relevant
artifacts, not an arbitrary number of recent messages.

Write context.md with the current objective, acceptance criteria and authorization
first. Then describe the contribution that could change the next decision, the
claims to challenge, strongest contrary evidence, relevant artifacts and setup,
in-flight work, and unknowns. Keep source facts, inference and proposals distinct.
Previous council conclusions retain their original snapshot and limitations. Their
run directories persist until pruned, so reread an earlier result.json or reply
rather than recalling it.

A Codex thread does not inherit the host conversation. After host compaction,
reread durable decisions and relevant live artifacts; acknowledge missing history.
Provide file-relative locations within the captured input scope rather than asking
a worker to follow historical absolute paths back into the changing live tree. Only an
unsandboxed role is pointed to the original project, for what its copy lacks (secrets,
installed packages, Git history); name any secret or service it must not use.

Choose capture scope from the question, including the tests, configurations and
fixtures needed to decide it. Git tracked/untracked selection is a convenience,
not proof that all dependencies were included. Non-Git capture uses explicit paths.
Known credential, configuration and cache paths met during selection are
omitted and recorded; that is not a secret scan. A missing dependency is a
coverage gap; do not fabricate a passing or failing empirical result.

Pause overlapping managed writers only during preparation. Capture refuses observed
changes, but cannot make arbitrary external writers atomic. After preparation,
Claude can continue independent live work while copy roles experiment in their
copies. Every run captures, whatever its workspaces: the capture fixes the inputs
and the reference for diffs and freshness, not where a role runs. A worktree role
starts from the capture on its own branch; a live role works in the working tree
itself, which other writers, Claude included, may keep changing. A copy role sees no
instruction files (AGENTS.md and the like) or project `.codex`; a worktree role sees
them as committed at HEAD, without their uncommitted edits; a live role sees them as
they are. State any project rule a role needs in the brief. The baseline and role
contracts are frozen; changing the context or authorization requires another
invocation. Model, effort, selection and service_tier fields alone can be filled
after actual-cwd discovery.

At reconciliation, --freshness checks the captured filesystem scope, the recorded
omission list and the staged context, not the user's current intention or external
service state. Compare both the current objective
and artifacts. Recheck affected findings after changes; if the dependency scope is
uncertain, recapture rather than claiming an old result proves current correctness.

Exact input shapes and capture limitations are in
[invocation-contract.md](invocation-contract.md).
