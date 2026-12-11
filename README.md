# NBA Cross-Era Player Comparison & Query Workload Analysis (DSCI 551)

A relational data pipeline and interactive Streamlit application for comparing NBA player statistics across eras using season-level benchmarks, era-adjusted metrics, and live MySQL `EXPLAIN ANALYZE` execution plans.

## Architecture Overview

* **SQLite (`nba_eras.db`):** Serves as the local analytical store for initialization, era-adjustment calculations, player comparisons, and era summary views.
* **MySQL (`nba_eras`):** Stores the InnoDB relational schema with primary keys, foreign keys, and secondary indexes loaded in dependency order (`season_benchmarks` -> `player_stats` -> `era_adjusted_stats`) for query execution and `EXPLAIN ANALYZE` benchmarking.
* **Streamlit Interface:** Provides side-by-side player comparisons (`Regular Season`, `Playoffs`, `All Games`), era summary statistics, and an interactive tab to run `EXPLAIN ANALYZE` with temporary index experiments.

## Key Project Files

* `main.py` — CLI entry point (`--init` to initialize SQLite tables and era-adjusted stats; default mode launches the Streamlit app).
* `main_menu.py` — Streamlit UI for player selection, game-type filtering, metric cards, era summaries, and the `EXPLAIN ANALYZE` tab.
* `database_initialization.py` — Initializes SQLite tables (`schema.sql`) and loads/cleans raw NBA player-game records.
* `era_adjustment.py` — Computes `season_benchmarks` and populates `era_adjusted_stats` (`points_adj`, `assists_adj`, `rebounds_adj`, `ts_pct_diff`).
* `player_comparison.py` — Queries SQLite for player dropdown options and career/era-adjusted player comparisons.
* `summary_statistics.py` — Queries SQLite `season_benchmarks` grouped by era.
* `load_sqlite_to_mysql.py` — Recreates MySQL `nba_eras` tables in `LOAD_ORDER` (`season_benchmarks`, `player_stats`, `era_adjusted_stats`) with `InnoDB` keys, foreign keys, and indexes, then batch-inserts rows from `nba_eras.db`.
* `explain_workload_tab.py` — Runs MySQL `EXPLAIN ANALYZE` on benchmark queries (`Q1` and `Q2`) before and after creating/dropping temporary test indexes.
* `schema.sql` — Relational schema definitions and index statements.
* `requirements.txt` — Python dependencies (`pandas`, `mysql-connector-python`, `streamlit`).

## Setup & Execution

### 1. Install Dependencies

pip install -r requirements.txt

### 2. Initialize SQLite & Build Era-Adjusted Stats

python main.py --init

### 3. Load Data into MySQL (`nba_eras`)

Ensure the `nba_eras` database exists in MySQL and set `MYSQL_PASSWORD` if your `root` user requires a password:

$env:MYSQL_PASSWORD="your_mysql_password"
python load_sqlite_to_mysql.py

### 4. Run the Streamlit Dashboard

streamlit run main.py

## Query Workload & Benchmarking

* **Q1 (Player Comparison):** Joins `player_stats`, `era_adjusted_stats`, and `season_benchmarks`, filters by `personId` and `gameType`, and aggregates raw vs. era-adjusted scoring and true shooting efficiency.
* **Q2 (Era Benchmarks):** Aggregates `season_benchmarks` by `era_name` and orders by `start_year`.

Open the **Query Plan & Index Experiment (Before vs. After)** section in the app to capture before-and-after `EXPLAIN ANALYZE` execution plans for Q1 and Q2.
