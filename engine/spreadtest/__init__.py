"""The options spread past-data test (plan 44; ADR-0069 item 9).

A written rule (`rule`), a replay of it on a simulated pot (`runner`), its scorer (`score`) and its attempt list
(`attempts`). The test is apart from the paper pots: nothing here imports `engine.spreadtrade`, `engine.cryptotrade` or
`engine.daytrade`, and none of them imports this package. A value both use is read from the config file, not shared in code.
"""
