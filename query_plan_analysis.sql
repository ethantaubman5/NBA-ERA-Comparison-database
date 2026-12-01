-- 1. Multi-table JOIN + filter + GROUP BY aggregation (player comparison query)
EXPLAIN ANALYZE
SELECT
    p.personId,
    TRIM(CONCAT(COALESCE(p.firstName, ''), ' ', COALESCE(p.lastName, ''))) AS player_name,
    COUNT(*) AS games_played,
    ROUND(AVG(p.points), 1) AS raw_ppg,
    ROUND(AVG(e.points_adj), 1) AS era_adj_ppg,
    ROUND(
        (SUM(p.points) * 100.0)
        / NULLIF(2.0 * (SUM(COALESCE(p.fieldGoalsAttempted, 0)) + 0.44 * SUM(COALESCE(p.freeThrowsAttempted, 0))), 0),
        1
    ) AS raw_ts_pct,
    ROUND(
        (
            (SUM(p.points) * 100.0)
            / NULLIF(2.0 * (SUM(COALESCE(p.fieldGoalsAttempted, 0)) + 0.44 * SUM(COALESCE(p.freeThrowsAttempted, 0))), 0)
        ) - (AVG(b.season_ts_pct) * 100.0),
        2
    ) AS ts_vs_era_pct
FROM player_stats p
JOIN era_adjusted_stats e
    ON p.personId = e.personId
   AND p.gameId = e.gameId
LEFT JOIN season_benchmarks b
    ON p.season_year = b.season_year
WHERE p.personId IN (2544, 893)
  AND p.gameType = 'Regular Season'
GROUP BY p.personId, player_name;

-- 2. Era aggregation + ordering query
EXPLAIN ANALYZE
SELECT
    era_name,
    MIN(season_year) AS start_year,
    MAX(season_year) AS end_year,
    SUM(total_player_games) AS player_games,
    ROUND(AVG(avg_points), 2) AS era_avg_ppg,
    ROUND(AVG(season_ts_pct) * 100.0, 2) AS era_ts_pct
FROM season_benchmarks
GROUP BY era_name
ORDER BY start_year;
