# Fix 24.24: two writers at once never double a registry line

What changed: `trials.append` makes `<registry>.lock` by exclusive create, reads and appends while it holds
it, and deletes it after. A lock that exists makes the append refuse, naming the lock, with nothing written.
A stale lock is reported and never removed.

Why: audit finding S4-I (registry half). Read then append without a lock let two writers each see the line
absent and both write it, which doubled N.

Result: `tests/test_trials.py` (A46): a held lock refuses a second writer, a stale lock stays, and the same
lines appended twice stay once. The decision log's half (`loop_log.append`) is an open question.
