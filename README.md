# NBA Cross-Era Player Comparison & Query Workload Analysis (DSCI 551)

Project for comparing NBA player stats across eras using season benchmarks, era-adjusted numbers, and MySQL `EXPLAIN ANALYZE` plans through a Streamlit app.

## How It's Set Up

* **SQLite (`nba_eras.db`):** Local store for setting up tables, running era adjustments, and powering player comparisons and era summaries in the app.
* **MySQL (`nba_eras`):** `InnoDB` database with primary keys, foreign keys, and secondary indexes loaded in dependency order (`season_benchmarks` -> `player_stats` -> `era_adjusted_stats`) for running `EXPLAIN ANALYZE` benchmarks.
* **Streamlit App:** Lets you compare two players across `Regular Season`, `Playoffs`, and `All Games`, view era summary stats, and test `EXPLAIN ANALYZE` before and after temporary indexes.

## Files in the Project

* `main.py` — Runs `--init` to build SQLite tables and era-adjusted stats, or starts the Streamlit app by default.
* `main_menu.py` — Streamlit UI for picking players, filtering game types, viewing metrics and era summaries, and opening the `EXPLAIN ANALYZE` tab.
* `database_initialization.py` — Sets up SQLite tables from `schema.sql` and loads/cleans raw NBA player-game data.
* `era_adjustment.py` — Builds `season_benchmarks` and calculates `era_adjusted_stats` (`points_adj`, `assists_adj`, `rebounds_adj`, `ts_pct_diff`).
* `player_comparison.py` — Queries SQLite for player choices and side-by-side player comparisons.
* `summary_statistics.py` — Queries SQLite `season_benchmarks` grouped by era.
* `load_sqlite_to_mysql.py` — Drops/recreates MySQL `nba_eras` tables in `LOAD_ORDER` (`season_benchmarks`, `player_stats`, `era_adjusted_stats`) with `InnoDB` keys, foreign keys, and indexes, then inserts rows from `nba_eras.db` in batches.
* `explain_workload_tab.py` — Runs MySQL `EXPLAIN ANALYZE` on Q1 and Q2 before and after adding/removing temporary indexes.
* `schema.sql` — Table and index definitions.
* `requirements.txt` — Python packages (`pandas`, `mysql-connector-python`, `streamlit`).

## Running It

### 1. Install packages

py -m pip install -r requirements.txt

### 2. Build SQLite database and era-adjusted stats

py main.py --init

### 3. Load data into MySQL (`nba_eras`)

Make sure the `nba_eras` database exists in MySQL first, then set `MYSQL_PASSWORD` if needed and run the loader:

$env:MYSQL_PASSWORD="your_mysql_password"
py load_sqlite_to_mysql.py

### 4. Start the Streamlit app

py -m streamlit run main.py
