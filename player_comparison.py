import pandas as pd
from database_initialization import get_connection


def get_player_options() -> pd.DataFrame:
    query = """
        SELECT DISTINCT
            personId,
            TRIM(COALESCE(firstName, '') || ' ' || COALESCE(lastName, '')) AS player_name
        FROM player_stats
        WHERE TRIM(COALESCE(firstName, '') || ' ' || COALESCE(lastName, '')) != ''
        ORDER BY player_name;
    """
    with get_connection() as conn:
        return pd.read_sql_query(query, conn)


def compare_two_players(
    player1_id: int,
    player2_id: int,
    game_type: str = "Regular Season",
) -> pd.DataFrame:
    game_filter = "AND p.gameType = ?" if game_type != "All Games" else ""
    params: list[int | str] = [int(player1_id), int(player2_id)]
    if game_type != "All Games":
        params.append(game_type)

    query = f"""
        SELECT
            p.personId,
            TRIM(COALESCE(p.firstName, '') || ' ' || COALESCE(p.lastName, '')) AS player_name,
            MIN(p.era_name) AS first_era,
            MAX(p.era_name) AS last_era,
            MIN(p.season_label) AS first_season,
            MAX(p.season_label) AS last_season,
            COUNT(*) AS games_played,
            ROUND(AVG(p.points), 1) AS raw_ppg,
            ROUND(AVG(e.points_adj), 1) AS era_adj_ppg,
            ROUND(AVG(p.assists), 1) AS raw_apg,
            ROUND(AVG(e.assists_adj), 1) AS era_adj_apg,
            ROUND(AVG(p.reboundsTotal), 1) AS raw_rpg,
            ROUND(AVG(e.rebounds_adj), 1) AS era_adj_rpg,
            ROUND(AVG(p.steals), 1) AS raw_spg,
            ROUND(AVG(p.turnovers), 1) AS raw_tpg,
            ROUND(
                (SUM(p.points) * 100.0)
                / NULLIF(
                    2.0 * (
                        SUM(COALESCE(p.fieldGoalsAttempted, 0))
                        + 0.44 * SUM(COALESCE(p.freeThrowsAttempted, 0))
                    ),
                    0
                ),
                1
            ) AS raw_ts_pct,
            ROUND(
                (
                    (SUM(p.points) * 100.0)
                    / NULLIF(
                        2.0 * (
                            SUM(COALESCE(p.fieldGoalsAttempted, 0))
                            + 0.44 * SUM(COALESCE(p.freeThrowsAttempted, 0))
                        ),
                        0
                    )
                ) - (AVG(b.season_ts_pct) * 100.0),
                2
            ) AS ts_vs_era_pct
        FROM player_stats p
        JOIN era_adjusted_stats e
            ON p.personId = e.personId
           AND p.gameId = e.gameId
        LEFT JOIN season_benchmarks b
            ON p.season_year = b.season_year
        WHERE p.personId IN (?, ?)
          {game_filter}
        GROUP BY p.personId, player_name;
    """
    with get_connection() as conn:
        return pd.read_sql_query(query, conn, params=params)
