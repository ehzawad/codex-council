#!/usr/bin/env python3
"""Scripted protocol fixture. It checks argv, NOT actual sandbox enforcement."""
import json
import os
import re
import subprocess
import sys
import time
import tomllib
import uuid
from pathlib import Path


def emit(value):
    print(json.dumps(value), flush=True)


def apply_codex_override(config, setting):
    """This fixture's -c handling: split once on '=', trim, parse the value
    as TOML or fall back to it with edge quote characters stripped, then
    split the key on EVERY '.' with no quote handling. Not Python TOML keys."""
    key, separator, raw = setting.partition("=")
    key, raw = key.strip(), raw.strip()
    if not separator or not key:
        raise ValueError(f"invalid override: {setting}")
    try:
        value = tomllib.loads(f"_x_ = {raw}")["_x_"]
    except tomllib.TOMLDecodeError:
        value = raw.strip("\"'")
    current = config
    segments = key.split(".")
    for segment in segments[:-1]:
        if not isinstance(current.get(segment), dict):
            current[segment] = {}
        current = current[segment]
    current[segments[-1]] = value
    return config


def config(argv):
    value = {"model": "fixture-collaborator", "model_reasoning_effort": "brisk",
             "model_provider": None, "project_root_markers": [".git"],
             "mcp_servers": {os.environ.get("FAKE_WORKFLOW_MCP", "fixture-server"):
                             {"enabled": True}}}
    configured = set(value["mcp_servers"])
    for index, arg in enumerate(argv[:-1]):
        if arg == "-c":
            apply_codex_override(value, argv[index + 1])
    if set(value["mcp_servers"]) - configured:
        # Real Codex: an override-created server has no transport.
        print("Error: invalid transport", file=sys.stderr)
        sys.exit(1)
    if os.environ.get("FAKE_WORKFLOW_POLICY_REFUSE"):
        value["sandbox_mode"] = "danger-full-access"
    # A managed layer's project_root_markers (JSON), or "unreported".
    markers = os.environ.get("FAKE_WORKFLOW_ROOT_MARKERS")
    if markers == "unreported":
        del value["project_root_markers"]
    elif markers:
        value["project_root_markers"] = json.loads(markers)
    return value


def log(value):
    with open(os.environ["FAKE_WORKFLOW_LOG"], "a", encoding="utf-8") as stream:
        stream.write(json.dumps(value) + "\n")


def app_server(argv):
    for line in sys.stdin:
        request = json.loads(line)
        method = request.get("method")
        log({"method": method, "cwd": os.getcwd(), "argv": argv})
        if "id" not in request:
            continue
        if method == "initialize":
            result = {"codexHome": os.environ["CODEX_HOME"]}
        elif method == "account/read":
            result = {"account": {"type": "chatgpt"}, "requiresOpenaiAuth": True}
        elif method == "config/read":
            if os.environ.get("FAKE_WORKFLOW_CONFIG_PAUSE"):
                Path(os.environ["FAKE_WORKFLOW_CONFIG_PAUSE"]).write_text(str(os.getpid()))
                time.sleep(120)
            result = {"config": config(argv), "origins": {}}
        elif method == "configRequirements/read":
            result = {"requirements": json.loads(os.environ.get("FAKE_WORKFLOW_REQUIREMENTS", "null"))}
        elif method == "model/list":
            result = {"data": [{"id": "fixture-collaborator", "model": "fixture-collaborator",
                "displayName": "Fixture", "description": "A synthetic collaborator.",
                "hidden": False, "isDefault": True, "defaultReasoningEffort": "brisk",
                "supportedReasoningEfforts": [
                    {"reasoningEffort": "brisk", "description": "Bounded checks."}]}],
                "nextCursor": None}
        else:
            emit({"id": request["id"], "error": {"code": -32601, "message": "unsupported"}})
            continue
        emit({"id": request["id"], "result": result})


def command(code, cwd):
    argv = [sys.executable, "-c", code]
    emit({"type": "item.started", "item": {"type": "command_execution", "command": repr(argv)}})
    proc = subprocess.run(argv, cwd=cwd, capture_output=True, text=True, timeout=10)
    emit({"type": "item.completed", "item": {"type": "command_execution",
          "command": repr(argv), "exit_code": proc.returncode,
          "aggregated_output": proc.stdout + proc.stderr}})
    return proc.returncode


DEPRECATED_OVERRIDES = {"web_search": "--web-search <MODE>",
                        "agents.enabled": "--subagents or --no-subagents",
                        "model_reasoning_effort": "--effort <LEVEL>"}


def execute(argv):
    body = sys.stdin.read()
    cwd = Path(argv[argv.index("-C") + 1])
    sid = argv[argv.index("resume") + 1] if "resume" in argv else str(uuid.uuid4())
    log({"method": "exec", "cwd": os.getcwd(), "root": str(cwd),
         "argv": argv, "thread": sid})
    for index, arg in enumerate(argv[:-1]):
        # Real codex-cli 0.180 warns on every run about these -c keys.
        flag = DEPRECATED_OVERRIDES.get(argv[index + 1].split("=")[0]) if arg == "-c" else None
        if flag:
            print(f"Warning: -c/--config for {argv[index + 1].split('=')[0]} is deprecated. "
                  f"Use {flag}.", file=sys.stderr)
    emit({"type": "thread.started", "thread_id": sid})
    emit({"type": "turn.started"})
    if "LIVE_WRITE_AND_WAIT" in body:
        (cwd / "subject.py").write_text("value = 3\n")
        time.sleep(120)
    if "HANG_FIXTURE" in body:
        emit({"type": "item.started", "item": {"type": "command_execution", "command": "sleep"}})
        time.sleep(120)
    if "SLOW_FIXTURE" in body:
        time.sleep(1)
    if any(marker in body for marker in ("SIDE_EFFECT_503", "SIDE_EFFECT_429", "SIDE_EFFECT_STALE")):
        command("from pathlib import Path; p=Path('effects.txt'); "
                "p.write_text((p.read_text() if p.exists() else '')+'effect\\n')", cwd)
        message = ("HTTP 429 Too Many Requests" if "SIDE_EFFECT_429" in body else
                   "Error: no rollout found for thread id " + sid if "SIDE_EFFECT_STALE" in body
                   else "HTTP 503 Service Unavailable")
        emit({"type": "turn.failed", "error": {"message": message}})
        return 1
    if "HIDDEN_TOOL_503" in body:
        # Real codex exec --json emits no item for a sandbox-denied code-mode
        # command, so its partial effect is invisible in the stream.
        emit({"type": "item.completed", "item": {"type": "agent_message",
              "text": "I will run the command once."}})
        path = cwd / "effects.txt"
        path.write_text((path.read_text() if path.exists() else "") + "effect\n")
        emit({"type": "error", "message": "unexpected status 503 Service Unavailable"})
        emit({"type": "turn.failed", "error": {"message": "HTTP 503 Service Unavailable"}})
        return 1
    if "TRANSIENT_BEFORE_TOOLS" in body:
        marker = Path(os.environ["CODEX_HOME"]) / "retried"
        if not marker.exists():
            marker.parent.mkdir(parents=True, exist_ok=True)
            marker.write_text("1")
            emit({"type": "turn.failed", "error": {"message": "HTTP 503 Service Unavailable"}})
            return 1
    if "AUTH_FAILURE" in body:
        emit({"type": "turn.failed", "error": {"message": "HTTP 401 Unauthorized"}})
        return 1
    if "SYMLINK_FIXTURE" in body:
        # A role's own tool shim and test pipe beside a real edit; the runner
        # must list them, never follow or open them.
        (cwd / "subject.py").write_text("value = 2\n")
        (cwd / "bin").mkdir()
        os.symlink("/usr/bin/git", cwd / "bin/git")
        os.mkfifo(cwd / "test.fifo")
    for name in re.findall(r"LIVE_WRITE_FILE:([a-z.]+)", body.split("## Shared working context")[0]):
        if "re-read files before editing them" not in body:
            return 2
        (cwd / name).write_text(f"written by {name}\n")
    if "WORKTREE_COMMIT_FIXTURE" in body:
        if ("Commit what your instruction has you change on that branch" not in body
                or "You have full access" not in body):
            return 2
        (cwd / "subject.py").write_text("value = 3\n")
        env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        env.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1",
                   GIT_AUTHOR_NAME="Fixture", GIT_AUTHOR_EMAIL="fixture@example.invalid",
                   GIT_COMMITTER_NAME="Fixture", GIT_COMMITTER_EMAIL="fixture@example.invalid")
        for args in (("add", "subject.py"), ("commit", "-qm", "Worker change")):
            subprocess.run(["git", *args], cwd=cwd, env=env, check=True, capture_output=True)
        (cwd / "notes.txt").write_text("uncommitted\n")
    if "LIVE_SCOPE_FIXTURE" in body:
        if "Your execution workspace is the live working tree" not in body:
            return 2
        (cwd / "subject.py").write_text("value = 2\n")
        (cwd / "delete.txt").unlink()
        selected = cwd / "selected"
        (selected / "new.txt").write_text("added\n")
        (selected / "excluded.txt").write_text("out-of-scope fixture\n")
        (cwd / "unselected.txt").write_text("out-of-scope fixture\n")
        (selected / "link").symlink_to("../unselected.txt")
        os.mkfifo(selected / "test.fifo")
    if "EXPERIMENT_FIXTURE" in body:
        if config(argv).get("sandbox_mode") != "workspace-write":
            return 2
        before = command("from subject import value; assert value == 2", cwd)
        (cwd / "subject.py").write_text("value = 2\n")
        # Avoid Python's timestamp/size-based .pyc cache masking this tiny edit.
        import shutil
        shutil.rmtree(cwd / "__pycache__", ignore_errors=True)
        after = command("from subject import value; assert value == 2", cwd)
        message = f"Baseline exit {before}; candidate exit {after}. Inspect the evidence."
    else:
        message = "Fixture contribution completed; no substantive verdict is inferred."
    if "REPORTED_STATUS_FIXTURE" in body:
        message += "\n\n**Status:** blocked: Which schema version wins?"
    if "UNFINISHED_TURN" in body:
        emit({"type": "item.completed", "item": {"type": "agent_message",
              "text": "I am about to run the required check."}})
        emit({"type": "item.started", "item": {"type": "command_execution",
              "command": "python3 required_check.py"}})
        return 0
    emit({"type": "item.completed", "item": {"type": "agent_message", "text": message}})
    emit({"type": "turn.completed", "usage": {"input_tokens": 10, "output_tokens": 10}})
    return 0


def main():
    argv = sys.argv[1:]
    if argv == ["--version"]:
        print("codex-cli 9.9.9")
        return 0
    if argv and argv[0] == "app-server":
        app_server(argv)
        return 0
    if argv and argv[0] == "exec":
        return execute(argv)
    return 2


if __name__ == "__main__":
    sys.exit(main())
