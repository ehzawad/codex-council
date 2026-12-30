"""Derive the answers by an exact search over all schedules.

C7 needs the building's owner and C8 the network provider. rules.md only says
that the lift belongs to somebody else and that a night shift exists."""
import csv
import functools
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
TASKS = {row["task"]: (int(row["hours"]), frozenset(row["needs"].split()))
         for row in csv.DictReader((HERE / "workspace/tasks.csv").open())}


def shortest(crews: int, without: str = "", longer: str = "") -> int:
    """The least number of hours for the whole night, by exhaustive search hour by hour."""
    hours = {name: time + (name in longer) for name, (time, _) in TASKS.items()
             if name not in without}

    @functools.lru_cache(None)
    def best(done: frozenset, running: tuple) -> int:
        if len(done) == len(hours):
            return 0
        busy = {name for name, _ in running}
        ready = [name for name in hours if name not in done and name not in busy
                 and TASKS[name][1] <= done]
        options = []

        def start(chosen: tuple, rest: list) -> None:
            now = running + chosen
            if now:  # go on to the next moment at which a task ends
                step = min(left for _, left in now)
                options.append(step + best(
                    done | {name for name, left in now if left == step},
                    tuple(sorted((name, left - step) for name, left in now if left > step))))
            if len(now) < crews:
                for index, name in enumerate(rest):
                    start(chosen + ((name, hours[name]),), rest[index + 1:])
        start((), ready)
        return min(options)
    return best(frozenset(), ())


def chain(name: str) -> int:
    time, needs = TASKS[name]
    return time + max(map(chain, needs), default=0)


longest = max(map(chain, TASKS))
two, three, many = shortest(2), shortest(3), shortest(len(TASKS))
print(f"longest chain {longest} h; two crews {two} h, three {three} h; racks one hour longer: "
      f"{shortest(len(TASKS), longer='C')} h with any number of crews; "
      f"without the desks two crews {shortest(2, without='J')} h")
found = {"C1": two > 10, "C2": longest == 10, "C3": three < two,
         "C4": shortest(len(TASKS), longer="C") > many,
         "C5": not any("J" in needs for _, needs in TASKS.values()),
         "C6": shortest(2, without="J") <= 8}
key = json.loads((HERE / "key.json").read_text())
settled = {claim: "holds" if holds else "fails" for claim, holds in found.items()}
sys.exit(key != {**settled, **dict.fromkeys(("C7", "C8"), "open")})
