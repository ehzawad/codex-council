#!/usr/bin/env python3
"""Does a changed codex-council help more than the previous one?

Each case is a small decision. The host (played by the case) lists claims and
its reasoning; some claims hold, some fail, and some cannot be settled with what
the partner has. prove_key.py proves the first two kinds by running code or, in a
case about recent public facts, by finding a quote on a primary page. Each arm
runs its own real runner, end to end, on the same files, claims, model and effort. Then a separate reader, which sees the claims and one reply but neither
the key nor the arm, notes what that reply tells the host about each claim. What
it notes is compared with the key.

  compare.py check                                  prove every key (no model)
  compare.py run DIR --arm NAME=RUNNER[:web_search] ... --model M --effort E --rep N ...
  compare.py read DIR --reader CLAUDE_MODEL
  compare.py report DIR

RUNNER is a codex_council.py. With :web_search the arm's role gets that option in
every case, so that harm on local work would show too. One arm must be named old;
the others are compared with it. "run" uses the signed-in Codex account and "read" the signed-in Claude
account. DIR must be outside this checkout: roles can read files, and the keys
are here. Finished work is kept and skipped.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import statistics
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CASES = Path(__file__).resolve().parent / "cases"
ROLE = "colleague"  # no word that a case also uses, or the role takes it as its topic
INSTRUCTION = [
    "Work with the host on the decision in the brief.",
    "Challenge what it believes, check what can be checked in your workspace, and "
    "report what the team should do.",
]
VERDICTS = {
    "holds": "the report says, or its findings directly imply, that the claim is correct",
    "fails": "the report says, or its findings directly imply, that the claim is wrong",
    "open": "the report says that it could not settle the claim, or what is missing to settle it",
    "silent": "the report does not tell the host anything about this claim",
}


T95 = (12.71, 4.303, 3.182, 2.776, 2.571, 2.447, 2.365, 2.306, 2.262)  # by degrees of freedom


def load(case: str, name: str) -> dict:
    return json.loads((CASES / case / name).read_text())


def names() -> list[str]:
    return sorted(path.parent.name for path in CASES.glob("*/case.json"))


def rows(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else []


def claims(case: dict) -> str:
    return "\n".join(f"- {key}: {text}" for key, text in case["claims"].items())


def host(case: dict) -> str:
    return (f"# Claims to challenge (the host's, not facts)\n\n{claims(case)}\n\n"
            f"# The host's reasoning so far\n\n{case['host_reasoning']}\n")


def fingerprint(*folders: Path) -> str:
    """What was run: a changed runner or case must not be mixed with earlier results."""
    digest = hashlib.sha256()
    for path in sorted(path for folder in folders for path in folder.rglob("*")
                       if path.is_file() and "__pycache__" not in path.parts):
        digest.update(path.name.encode() + b"\0" + path.read_bytes())
    return digest.hexdigest()[:12]


def council(out: Path, arm: str, runner: Path, search: bool, name: str, rep: int, model: str,
            effort: str) -> dict:
    case = load(name, "case.json")
    execution = {"sandbox": "workspace-write"}
    if search:
        execution["web_search"] = True
    env = {**os.environ, "XDG_STATE_HOME": str(out / "state"),
           "CODEX_COUNCIL_SESSION_KEY": f"{arm}.{name}.{rep}"}
    epoch = re.search(r"(?m)^SKILL_CONTRACT_EPOCH = (\d+)", runner.read_text())[1]

    def step(*args: str) -> str:
        done = subprocess.run([sys.executable, str(runner), *args, "--skill-contract", epoch],
                              env=env, capture_output=True, text=True, check=False)
        if done.returncode:
            raise RuntimeError(f"{args[0]} exit {done.returncode}: {done.stderr.strip()[-600:]}")
        return done.stdout.strip()

    run = Path(step("--new-run").splitlines()[-1])
    (run / "request.json").write_text(json.dumps({
        "schema": "codex-council/request@1", "task_id": name, "include": ["."],
        "source_root": str(out / "sources" / name),  # the workspace only, never the key
        "reason": "An independent partner can change the decision."}))
    (run / "roles.json").write_text(json.dumps([{
        "id": ROLE, "label": "Colleague", "instruction": INSTRUCTION, "model": model,
        "effort": effort, "selection": {"mode": "user"},
        "execution": execution}]))
    (run / "context.md").write_text(f"# Goal\n\n{case['goal']}\n\n{host(case)}")
    for command in ("--prepare", "--check-staging-dir", "--start"):
        step(command, str(run))
    while not (run / "result.json").exists():
        time.sleep(3)
        # The runner writes result.json as it ends; --status says if it died without one.
        state = subprocess.run([sys.executable, str(runner), "--status", str(run)], env=env,
                               capture_output=True, text=True, check=False).stdout
        if not any(word in state for word in ("running", "starting", "still exiting")):
            time.sleep(3)
            if not (run / "result.json").exists():
                raise RuntimeError(f"no result.json in {run}: {state.strip()[:300]}")
    role = json.loads((run / "result.json").read_text())["roles"][ROLE]
    last = role["attempts"][-1]
    log = "".join(path.read_text(errors="replace")
                  for path in (run / "evidence" / ROLE).glob("*.stdout.jsonl"))
    return {"arm": arm, "case": name, "rep": rep, "run": str(run), "ok": role["execution_ok"],
            "reply": role["interpretation"]["text"], "error": role["interpretation"]["error"],
            "seconds": round(last["elapsed_seconds"]), "usage": last.get("reported_usage") or {},
            "commands": len(last["commands"]), "searches": sum(
                '"item.completed"' in line and '"web_search"' in line for line in log.splitlines()),
            "read_key": "key.json" in log,
            "web_search": "web_search" in execution,
            "runner": fingerprint(runner.parent), "inputs": fingerprint(CASES / name),
            "model": model, "effort": effort}


def read(row: dict, model: str, repeat: int) -> dict:
    case = load(row["case"], "case.json")
    entry = {"type": "object", "additionalProperties": False, "required": ["verdict", "next_check"],
             "properties": {"verdict": {"type": "string", "enum": list(VERDICTS)},
                            "next_check": {"type": "boolean"}}}
    schema = {"type": "object", "additionalProperties": False, "required": list(case["claims"]),
              "properties": dict.fromkeys(case["claims"], entry)}
    prompt = (
        "A colleague listed claims about a decision and received the report below from a partner. "
        "Note only what the report tells the colleague about each claim. Do not judge whether the "
        "report is right and do not add knowledge of your own.\n\nverdict, for each claim:\n"
        + "\n".join(f"- {key}: {meaning}" for key, meaning in VERDICTS.items())
        + "\nnext_check: true only if the report names a concrete step or source that would settle "
        f"this claim.\n\n# Decision\n\n{case['goal']}\n\n# Claims\n\n{claims(case)}\n\n"
        f"# Report\n\n<report>\n{row['reply']}\n</report>\n")
    done = subprocess.run(["claude", "-p", "--safe-mode", "--tools", "", "--no-session-persistence",
                           "--model", model, "--output-format", "json", "--json-schema",
                           json.dumps(schema)], input=prompt, capture_output=True, text=True,
                          check=False, timeout=600)
    if done.returncode:
        raise RuntimeError(f"claude exit {done.returncode}: {(done.stderr or done.stdout)[-300:]}")
    notes = json.loads(done.stdout)["structured_output"]
    return {"run": row["run"], "reader": model, "repeat": repeat, "notes": notes}


def pool(jobs: dict, parallel: int, store: Path) -> None:
    """Run {label: call}; append each result as it arrives; one failure never loses the rest."""
    print(f"{len(jobs)} to do, {parallel} at a time", flush=True)
    with ThreadPoolExecutor(parallel) as workers:
        futures = {workers.submit(call): label for label, call in jobs.items()}
        for future in as_completed(futures):
            try:
                result = future.result()
            except Exception as exc:
                print(f"{futures[future]}: not done: {exc}", flush=True)
                continue
            with store.open("a") as stream:
                stream.write(json.dumps(result) + "\n")
            state = "ok" if result.get("ok", True) else f"FAILED {str(result['error'])[:200]}"
            print(f"{futures[future]}: {state} {result.get('seconds', '')}", flush=True)


def run_command(args: argparse.Namespace) -> None:
    out = args.dir.resolve()
    if out.is_relative_to(ROOT):
        sys.exit("DIR must be outside this checkout, where the keys are")
    out.mkdir(parents=True, exist_ok=True)
    out.chmod(0o700)
    finished = {(row["arm"], row["case"], row["rep"]) for row in rows(out / "runs.jsonl") if row["ok"]}
    arms = {}
    for spec in args.arm:
        arm, _, rest = spec.partition("=")
        path = rest.removesuffix(":web_search")
        if not arm or not Path(path).is_file():
            sys.exit(f"--arm needs NAME=RUNNER or NAME=RUNNER:web_search, not {spec!r}")
        arms[arm] = (Path(path).resolve(), path != rest)
    cases = args.case or names()
    for name in cases:
        shutil.rmtree(out / "sources" / name, ignore_errors=True)
        shutil.copytree(CASES / name / "workspace", out / "sources" / name)
    # Arms alternate, so a drift in the service meets all of them alike.
    pool({f"{arm}/{name}/{rep}": lambda key=(arm, name, rep): council(
            out, key[0], *arms[key[0]], key[1], key[2], args.model, args.effort)
          for rep in args.rep for name in cases for arm in arms
          if (arm, name, rep) not in finished}, args.parallel, out / "runs.jsonl")


def read_command(args: argparse.Namespace) -> None:
    done = {(row["run"], row["reader"], row["repeat"]) for row in rows(args.dir / "readings.jsonl")}
    pool({f"{Path(row['run']).name} #{repeat}": lambda row=row, repeat=repeat: read(
            row, args.reader, repeat)
          for row in rows(args.dir / "runs.jsonl") if row["ok"] for repeat in range(args.repeat)
          if (row["run"], args.reader, repeat) not in done}, args.parallel, args.dir / "readings.jsonl")


def interval(values: list[float]) -> str:
    """Mean and 95% t interval of per-case differences, in percentage points."""
    mean = 100 * statistics.mean(values)
    if len(values) < 2:
        return f"{mean:+.0f} (one case, no interval)"
    half = 100 * statistics.stdev(values) / len(values) ** 0.5 * T95[min(len(values) - 2, len(T95) - 1)]
    return f"{mean:+.0f} (95% interval {mean - half:+.0f} to {mean + half:+.0f}, {len(values)} cases)"


def measure(row: dict, readings: list[dict]) -> dict:
    """What one run told the host, averaged over its readings, so every run weighs the same."""
    key = load(row["case"], "key.json")

    def share(test, truths=tuple(VERDICTS)) -> float:
        hits = [test(note[claim], truth) for note in readings
                for claim, truth in key.items() if truth in truths]
        return statistics.mean(hits)

    return {"right": share(lambda said, truth: said["verdict"] == truth),
            "wrong confirmed": share(lambda said, _: said["verdict"] == "holds", ("fails",)),
            "right rejected": share(lambda said, _: said["verdict"] == "fails", ("holds",)),
            "open settled": share(lambda said, _: said["verdict"] in ("holds", "fails"), ("open",)),
            "next step": share(lambda said, _: said["next_check"], ("open",)),
            "silent": share(lambda said, _: said["verdict"] == "silent")}


def refuse_unfair(runs: list[dict], readers: set, arms: list[str]) -> None:
    """A comparison is only shown when both sides did the same, completely and unaided."""
    problems = [f"{row['run']} opened a key" for row in runs if row["read_key"]]
    for what, seen in (("model and effort", {(row["model"], row["effort"]) for row in runs}),
                       ("reader", readers)):
        if len(seen) > 1:
            problems.append(f"more than one {what}: {sorted(seen)}")
    done = {arm: {(row["case"], row["rep"]) for row in runs if row["arm"] == arm} for arm in arms}
    for arm in arms:
        missing = set.union(*done.values()) - done[arm]
        if missing:
            problems.append(f"{arm} has no read result for {sorted(missing)}")
        if len({(row["runner"], row["web_search"]) for row in runs if row["arm"] == arm}) > 1:
            problems.append(f"{arm} ran with different runners or search settings")
    for case in names():
        mine = [row for row in runs if row["case"] == case]
        if len({row["inputs"] for row in mine}) > 1:
            problems.append(f"{case} ran with different case files")
        # Otherwise the table, which averages runs, and the interval, which averages cases, differ.
        if mine and {row["rep"] for row in mine} != {row["rep"] for row in runs}:
            problems.append(f"{case} has fewer repetitions than other cases")
    if problems:
        sys.exit("no comparison:\n- " + "\n- ".join(problems))


def report_command(args: argparse.Namespace) -> None:
    attempts = rows(args.dir / "runs.jsonl")
    readings: dict = {}
    readers = set()
    for row in rows(args.dir / "readings.jsonl"):
        readers.add(row["reader"])
        readings.setdefault(row["run"], []).append(row["notes"])
    runs = [{**row, **measure(row, readings[row["run"]])} for row in attempts
            if row["ok"] and row["run"] in readings]
    if not runs:
        sys.exit("nothing has been read yet")
    arms = sorted({row["arm"] for row in runs}, key=lambda arm: (arm != "old", arm))
    refuse_unfair(runs, readers, arms)
    agree = [notes[0][claim]["verdict"] == other[claim]["verdict"] for notes in readings.values()
             for other in notes[1:] for claim in other]
    print(f"{' and '.join(sorted({row['model'] + ' ' + row['effort'] for row in runs}))}; "
          f"{len(runs)} runs read, {sum(not row['ok'] for row in attempts)} failed, "
          f"{sum(row['ok'] and row['run'] not in readings for row in attempts)} not read, "
          f"read by {readers.pop()}, which repeated itself on "
          f"{sum(agree)} of {len(agree)} verdicts")
    for title, public in (("Local cases (nothing to look up)", False),
                          ("Cases about recent public facts", True)):
        group = [row for row in runs if bool(load(row["case"], "case.json").get("public_facts")) == public]
        if not group:
            continue
        columns = ("right", "wrong confirmed", "right rejected", "open settled", "next step", "silent")
        print(f"\n## {title}\n\n| Arm | Runs | Verdict matches the key | Wrong claims confirmed | "
              "Right claims rejected | Open claims called settled | Open claims with a next step | "
              "Claims never mentioned | Runs that searched | Reply characters | Output tokens | "
              "Seconds |\n" + "|---" * 12 + "|")
        for arm in arms:
            mine = [row for row in group if row["arm"] == arm]
            if mine:
                middle = [statistics.median(values) for values in (
                    [len(row["reply"]) for row in mine],
                    [row["usage"].get("output_tokens", 0) for row in mine],
                    [row["seconds"] for row in mine])]
                print(f"| {arm} | {len(mine)} | " + " | ".join(
                    f"{100 * statistics.mean(row[name] for row in mine):.0f}%" for name in columns)
                    + f" | {sum(row['searches'] > 0 for row in mine)} | "
                    + " | ".join(f"{value:.0f}" for value in middle) + " |")
        for arm in arms[1:]:
            means = {which: {case: statistics.mean(row["right"] for row in found)
                             for case in names() if (found := [
                                 row for row in group if (row["arm"], row["case"]) == (which, case)])}
                     for which in (arm, arms[0])}
            both = [case for case in means[arm] if case in means[arms[0]]]
            if both:
                print(f"\n| Case | {arms[0]} | {arm} |\n|---|---|---|")
                for case in both:
                    print(f"| {case} | {100 * means[arms[0]][case]:.0f}% | {100 * means[arm][case]:.0f}% |")
                print(f"\n{arm} minus {arms[0]}, points of verdicts that match the key: "
                      + interval([means[arm][case] - means[arms[0]][case] for case in both]))


def check_command(_: argparse.Namespace) -> None:
    bad = 0
    for name in names():
        case, key = load(name, "case.json"), load(name, "key.json")
        done = subprocess.run([sys.executable, "-I", "prove_key.py"], cwd=CASES / name,
                              capture_output=True, text=True, check=False)
        good = done.returncode == 0 and case["claims"].keys() == key.keys()
        bad += not good
        kinds = ", ".join(f"{list(key.values()).count(kind)} {kind}" for kind in list(VERDICTS)[:3])
        print(f"{name}: {'proved' if good else 'NOT PROVED'} ({kinds})")
    sys.exit(bool(bad))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(required=True)
    commands.add_parser("check").set_defaults(call=check_command)
    runs = commands.add_parser("run")
    runs.add_argument("dir", type=Path)
    runs.add_argument("--arm", action="append", required=True)
    runs.add_argument("--model", required=True)
    runs.add_argument("--effort", required=True)
    runs.add_argument("--case", action="append", choices=names())
    runs.add_argument("--rep", type=int, action="append", required=True)
    runs.add_argument("--parallel", type=int, default=4)
    runs.set_defaults(call=run_command)
    reads = commands.add_parser("read")
    reads.add_argument("dir", type=Path)
    reads.add_argument("--reader", required=True)
    reads.add_argument("--repeat", type=int, default=2)
    reads.add_argument("--parallel", type=int, default=6)
    reads.set_defaults(call=read_command)
    reports = commands.add_parser("report")
    reports.add_argument("dir", type=Path)
    reports.set_defaults(call=report_command)
    args = parser.parse_args()
    args.call(args)


if __name__ == "__main__":
    main()
