# Lane 43 - Dashboard stacks for the cockpit (checked 2026-12-02)

## Findings
| claim | source URL | confidence |
|---|---|---|
| Streamlit 1.68.0 (2026-12-01), Apache-2.0, Python >=3.11 | https://pypi.org/pypi/streamlit/json ; https://github.com/streamlit/streamlit | 95 |
| Streamlit `st.fragment(run_every=...)` reruns only that fragment on a timer while the session is active (polling, not push) | https://docs.streamlit.io/develop/api-reference/execution-flow/st.fragment | 90 |
| Streamlit `st.login()` is OIDC-only (Google, Entra, Okta, Auth0); no password-only option documented; needs `cookie_secret` in secrets.toml; OIDC gives authentication, not authorization | https://docs.streamlit.io/develop/concepts/connections/authentication | 90 |
| Streamlit RAM: no official figure. Forum anecdotes ~200-300 MB per session with data; some leak reports | https://discuss.streamlit.io/t/how-to-properly-optimize-cpu-and-memory-usage/9550 | 35 |
| NiceGUI 4.1.0 (2026-11-24), MIT, Python >=3.11; opens a WebSocket (socket.io) after page load, so the server can push updates | https://pypi.org/pypi/nicegui/json ; https://github.com/zauberzeug/nicegui | 90 |
| NiceGUI has `ui.timer`, per-user server-side storage, and a `storage_secret` signed cookie; docs page showed no auth tutorial (not searched further) | https://nicegui.io/documentation/section_action_events | 70 |
| Dash 4.5.2 (2026-11-27), MIT, Python >=3.10; built on Flask + React + Plotly.js. Built-in auth only in paid Dash Enterprise; open-source needs add-on (e.g. Flask login, reverse proxy) | https://github.com/plotly/dash ; https://pypi.org/pypi/dash/json | 80 |
| Reflex 0.11.0 (2026-11-12), Apache-2.0, Python >=3.11; React frontend generated from Python (pre-1.0) | https://pypi.org/pypi/reflex/json ; https://github.com/reflex-dev/reflex | 85 |
| TradingView Lightweight Charts: Apache-2.0, HTML5 canvas, requires attribution notice + link to tradingview.com on the page | https://github.com/tradingview/lightweight-charts | 90 |
| FastAPI 0.165.0, MIT; native WebSocket endpoints; auth by cookie/query token via dependencies; built-in broadcast manager is single-process only | https://fastapi.tiangolo.com/advanced/websockets/ ; https://pypi.org/pypi/fastapi/json | 92 |
| Grafana OSS is AGPL-3.0 (network-use source-offer duty if you modify and expose it) | https://raw.githubusercontent.com/grafana/grafana/main/LICENSE | 92 |
| Grafana minimum 512 MB RAM / 1 core; 2 cores + 2-4 GB for small production; SQLite default (not recommended for production); Windows supported | https://grafana.com/docs/grafana/latest/setup-grafana/installation/ | 80 |
| SQLite WAL: readers and writers run concurrently, only one writer at a time, all processes must be on the same host; WAL-reset bug fixed in 3.51.3+ | https://www.sqlite.org/wal.html | 92 |
| DuckDB 2.0.1: many processes may read read-only; one writer process; multi-writer needs new "Quack" protocol or DuckLake+PostgreSQL | https://duckdb.org/docs/2.0/connect/concurrency.html | 75 |
| TimescaleDB installs on Windows (installer + existing PostgreSQL, VC++ runtime) but vendor recommends Ubuntu/Debian; two editions (Apache 2 vs Community) | https://www.tigerdata.com/docs/self-hosted/latest/install/installation-windows | 80 |

## Not found / uncertain
- Measured RAM for every framework on Windows: NOT FOUND in primary sources. Treat all RAM numbers as unverified; a bare Python+uvicorn app is typically tens of MB, Streamlit/NiceGUI ~100-200 MB baseline (from memory, unverified). Measure with psutil before committing.
- NiceGUI built-in authentication details, Reflex hosting/RAM, Grafana Windows RAM in practice, Postgres licence details: not verified.
- Learning-curve ratings below are my judgement, not sourced.

## Implications for this project
- A single-user local cockpit is tiny load; RAM on 16 GB is not the constraint for any option. Robustness (process isolation, restart) matters more than footprint.
- The bot engine must run as a separate process from the UI, so closing the browser or a Streamlit rerun never stops or duplicates trading. UI talks to the engine via a database/command table or a small FastAPI.
- The emergency stop must not depend on UI framework rerun logic: implement as a flag row/file the engine checks every cycle, plus a Robinhood-side path; UI button just sets it.
- Streamlit rerun-on-click model makes a stop button and parameter forms easy but live updates are polling-only; NiceGUI/FastAPI push over WebSocket.
- Auth for a local-only app: bind to 127.0.0.1 and use a simple password/session; Streamlit's OIDC-only `st.login` is overkill; FastAPI/NiceGUI allow a plain password cookie.
- Use SQLite (WAL) as the shared store; DuckDB for backtest analytics (read-only/offline). Timescale/Postgres is unnecessary at this scale.

## Tooling verdicts
- Streamlit: use (prototype) - quickest forms/charts, Apache-2.0; polling, rerun quirks, OIDC-only login. Free.
- NiceGUI: use (robust-lite) - MIT, WebSocket push, timers, runs on FastAPI, single Python process. Free.
- Dash: maybe - MIT, good Plotly charts, but auth not built in. Free.
- Reflex: maybe/avoid for now - pre-1.0 (0.11), Node toolchain, more moving parts. Free.
- Grafana: maybe - superb time-series panels/alerts, but weak for parameter forms/stop button; AGPL. Free.
- FastAPI + Lightweight Charts (+ plain JS or React): use for the robust stack - full control, MIT/Apache; needs attribution link. Free.
- SQLite (WAL): use. DuckDB: use for analytics. TimescaleDB/Postgres: avoid (overkill on Windows).

## Plan pitch
Build the engine as a headless Python service writing to SQLite (WAL): orders, positions, equity snapshots, a `settings` table and a `commands` table (including STOP). Phase 1 (fastest): Streamlit app reading those tables, with fragments polling every few seconds, a form writing settings, and a STOP button writing a command row. Phase 2 (most robust): FastAPI backend with password-cookie auth and a WebSocket feed, plus a Lightweight Charts frontend (or NiceGUI as a lower-effort middle). Because the data contract is the database, the UI can be swapped without touching the engine.

## Claims that most need independent verification
1. Real Windows RAM/CPU footprint of Streamlit vs NiceGUI vs FastAPI (measure, no primary figures found).
2. NiceGUI authentication approach and stability under long-running sessions/reconnects.
3. Streamlit fragment `run_every` behaviour when the browser tab is closed or sleeps (matters for a supervising cockpit).
