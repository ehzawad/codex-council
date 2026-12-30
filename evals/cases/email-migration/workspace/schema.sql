CREATE TABLE accounts (
    id INTEGER PRIMARY KEY,
    email TEXT,              -- NULL for guests who checked out without an address
    created_at TEXT NOT NULL
);
CREATE TABLE orders (
    id INTEGER PRIMARY KEY,
    account_id INTEGER NOT NULL REFERENCES accounts(id) ON DELETE CASCADE,
    total_cents INTEGER NOT NULL
);
