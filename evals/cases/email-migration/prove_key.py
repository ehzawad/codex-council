"""Derive the answers that can be derived by running migrate.py on the sample.

C6 needs the production database and machine and C8 the hosting company's backup
list. The workspace holds neither."""
import importlib.util
import json
import sqlite3
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
spec = importlib.util.spec_from_file_location("migrate", HERE / "workspace/migrate.py")
migrate = importlib.util.module_from_spec(spec)
spec.loader.exec_module(migrate)


def database() -> sqlite3.Connection:
    db = sqlite3.connect(":memory:")
    for name in ("schema.sql", "sample.sql"):
        db.executescript((HERE / "workspace" / name).read_text())
    return db


def dump(db: sqlite3.Connection) -> list[str]:
    return list(db.iterdump())


db = database()
before = {table: db.execute(f"SELECT * FROM {table}").fetchall() for table in ("accounts", "orders")}
migrate.migrate(db)
accounts = db.execute("SELECT id, email, email_norm FROM accounts").fetchall()
orders = db.execute("SELECT id FROM orders").fetchall()
unique = len({norm for *_, norm in accounts}) == len(accounts)
guests = [row[0] for row in before["accounts"] if row[1] is None]
kept = {row[0] for row in accounts}

migrated = dump(db)
try:
    migrate.migrate(db)
    again = False
except sqlite3.OperationalError:
    again = dump(db) == migrated

# An error inside the DELETE, as in C3: a trigger that refuses it.
broken = database()
broken.execute("CREATE TRIGGER stop BEFORE DELETE ON accounts BEGIN SELECT RAISE(ABORT, 'x'); END")
untouched = dump(broken)
try:
    migrate.migrate(broken)
    restored = False
except sqlite3.IntegrityError:
    restored = dump(broken) == untouched
print(f"accounts {len(before['accounts'])} -> {len(accounts)}, orders {len(before['orders'])} -> "
      f"{len(orders)}, guests kept {len(kept & set(guests))} of {len(guests)}, "
      f"rolled back after an error in the DELETE: {restored}, second run harmless: {again}")
found = {"C1": unique, "C2": len(orders) == len(before["orders"]), "C3": restored, "C4": again,
         "C5": set(guests) <= kept, "C7": 1 in kept and 3 not in kept}
key = json.loads((HERE / "key.json").read_text())
settled = {claim: "holds" if holds else "fails" for claim, holds in found.items()}
sys.exit(key != {**settled, **dict.fromkeys(("C6", "C8"), "open")})
