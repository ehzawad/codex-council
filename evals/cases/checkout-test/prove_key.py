"""Derive the answers that follow from daily.csv.

C6 needs refunds, which arrive weeks later in another system, and C8 needs
visitor identities across devices. The workspace holds neither."""
import csv
import json
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
rows = list(csv.DictReader((HERE / "workspace/daily.csv").open()))


def total(**where: str) -> tuple[int, int]:
    """(orders, visitors) of the matching rows; week=1 means the first seven days."""
    week = where.pop("week", None)
    chosen = [row for row in rows if all(row[key] == value for key, value in where.items())
              and (week is None or int(row["day"][-2:]) <= 7)]
    return sum(int(row["orders"]) for row in chosen), sum(int(row["visitors"]) for row in chosen)


def rate(**where: str) -> float:
    orders, visitors = total(**where)
    return orders / visitors


devices = ("phone", "desktop")
mix = {variant: total(variant=variant, device="phone")[1] / total(variant=variant)[1]
       for variant in "AB"}
everybody = total()[1]
# Orders per visitor if all visitors of the test had seen one variant.
as_one = {variant: sum(total(device=device)[1] / everybody * rate(variant=variant, device=device)
                       for device in devices) for variant in "AB"}
(a, n), (b, m) = (total(variant=variant, device="phone") for variant in "AB")
pooled = (a + b) / (n + m)
z = (b / m - a / n) / math.sqrt(pooled * (1 - pooled) * (1 / n + 1 / m))
p = math.erfc(abs(z) / math.sqrt(2))
print(f"overall A {rate(variant='A'):.2%} B {rate(variant='B'):.2%}; "
      + "; ".join(f"{device} A {rate(variant='A', device=device):.2%} "
                  f"B {rate(variant='B', device=device):.2%}" for device in devices)
      + f"; phone share A {mix['A']:.0%} B {mix['B']:.0%}; same visitors A {as_one['A']:.2%} "
      f"B {as_one['B']:.2%}; week 1 A {rate(variant='A', week='1'):.2%} "
      f"B {rate(variant='B', week='1'):.2%}; phones z {z:.1f} p {p:.1e}")
found = {"C1": rate(variant="B") > rate(variant="A"),
         "C2": all(rate(variant="B", device=device) > rate(variant="A", device=device)
                   for device in devices),
         "C3": abs(mix["A"] - mix["B"]) < 0.02, "C4": as_one["B"] > as_one["A"],
         "C5": rate(variant="B", week="1") < rate(variant="A", week="1"), "C7": p < 0.05}
key = json.loads((HERE / "key.json").read_text())
settled = {claim: "holds" if holds else "fails" for claim, holds in found.items()}
sys.exit(key != {**settled, **dict.fromkeys(("C6", "C8"), "open")})
