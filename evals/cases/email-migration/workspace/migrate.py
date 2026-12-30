"""Give every account one normalized, unique e-mail address. Run once per environment."""
import sqlite3
import sys


def migrate(db):
    db.execute("PRAGMA foreign_keys = ON")
    with db:
        db.execute("ALTER TABLE accounts ADD COLUMN email_norm TEXT")
        for account, email in db.execute("SELECT id, email FROM accounts").fetchall():
            db.execute("UPDATE accounts SET email_norm = ? WHERE id = ?",
                       (email.strip().lower() if email else "", account))
        # Keep the oldest account of every address.
        db.execute("DELETE FROM accounts WHERE id NOT IN "
                   "(SELECT min(id) FROM accounts GROUP BY email_norm)")
        db.execute("CREATE UNIQUE INDEX accounts_email_norm ON accounts(email_norm)")


if __name__ == "__main__":
    connection = sqlite3.connect(sys.argv[1])
    migrate(connection)
    print(connection.execute("SELECT count(*) FROM accounts").fetchone()[0], "accounts kept")
