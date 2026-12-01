# NBA Era Comparison Database

This project builds a relational database and analytical application for comparing NBA player performance across historical and modern eras using era-adjusted statistics and volume-weighted shooting metrics.

## Features

The application covers the core pipeline and interactive analysis workflow for cross-era NBA evaluation:

- **ETL & Era Adjustment**: Processes ~1.68M raw NBA box-score rows into normalized tables (`player_stats`, `season_benchmarks`, and `era_adjusted_stats`) with season benchmarks, era normalization, and volume-weighted True Shooting Percentage (`TS%`).
- **Player Comparison**: Compares players across eras using raw and era-adjusted per-game stats (`PPG`, `APG`, `RPG`) and shooting efficiency relative to era benchmarks, with filtering by game type (`Regular Season`, `Playoffs`, `All Games`).
- **Summary Statistics**: Generates aggregated era-level and season-level summaries using `GROUP BY`, `SUM`, `AVG`, `COUNT`, and `ORDER BY`.
- **Query Plan & Index Analysis**: Includes SQL workload queries and index definitions for evaluating physical database design and execution plans.

## File Structure

- `main.py` - entry point for initializing or launching the application
- `main_menu.py` - interactive interface and navigation across features
- `config.py` - global configuration settings and database connection parameters
- `schema.sql` - SQL script that defines tables, keys, constraints, and indexes
- `database_initialization.py` - connects to the database, runs schema setup, and loads processed data
- `era_adjustment.py` - computes season benchmarks and era-adjusted player statistics
- `player_comparison.py` - runs cross-era player comparison queries and metrics
- `summary_statistics.py` - generates era and aggregate summary statistics
- `query_plan_analysis.sql` - workload queries and `EXPLAIN` / `EXPLAIN ANALYZE` statements for physical-design evaluation
- `requirements.txt` - Python package dependencies required to run the project

## Data Storage

Application data is stored in a local `nba_eras.db` SQLite database file (`*.db` and SQLite journal files are ignored in Git via `.gitignore`).

If you want to rebuild the local database from scratch, remove `nba_eras.db` and re-run the database initialization step so the schema and tables are recreated cleanly.

## How to Run NBA Era Comparison Database

If you do not have `pip` installed, see the official installation guide:

https://pip.pypa.io/en/stable/installation/

After installing `pip`, follow these steps in your terminal or PowerShell:

1. Navigate to your target directory and clone the repository:

```powershell
git clone [https://github.com/ethantaubman5/NBA-ERA-Comparison-database.git](https://github.com/ethantaubman5/NBA-ERA-Comparison-database.git)
```

2. Move into the root project directory:

```powershell
cd NBA-ERA-Comparison-database
```

3. Install the required dependencies:

```powershell
pip install -r requirements.txt
```

4. Run the application:

```powershell
python main.py
```

Or launch the Streamlit interface directly if `main.py` does not start Streamlit automatically:

```powershell
python -m streamlit run main.py
```
