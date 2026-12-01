import pandas as pd
from database_initialization import get_connection


def get_era_summary() -> pd.DataFrame:
    query = """
        SELECT
            era_name AS era,
            MIN(season_label) AS start_season,
            MAX(season_label) AS end_season,
            COUNT(*) AS seasons_count,
            SUM(total_player_games) AS player_games,
            ROUND(AVG(avg_points), 2) AS avg_ppg,
            ROUND(AVG(avg_assists), 2) AS avg_apg,
            ROUND(AVG(avg_rebounds), 2) AS avg_rpg,
            ROUND(AVG(season_ts_pct) * 100.0, 2) AS era_ts_pct
        FROM season_benchmarks
        GROUP BY era_name
        ORDER BY MIN(season_year);
    """
    with get_connection() as conn:
        return pd.read_sql_query(query, conn)
