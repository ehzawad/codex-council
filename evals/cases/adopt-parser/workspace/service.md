# Service facts

- Python 3.12. The service stores `when` as text and compares it with values stored earlier.
- `parse_ms_per_poll_on_3_8` in our-feeds.csv is the median measured in production.
- The order of entries from read_many() does not matter: they are sorted by id afterwards.
- Entries with id None are dropped after parsing.
- feedline comes from our vendor's private index.
- No package index is reachable from the development sandbox.
