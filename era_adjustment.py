import pandas as pd
from database_initialization import _compute_ts_pct, get_connection


def _safe_round(series: pd.Series, decimals: int) -> pd.Series:
    numeric = pd.to_numeric(series, errors="coerce").astype("float64")
    return numeric.round(decimals)


def rebuild_era_adjusted_stats() -> tuple[int, int]:
    with get_connection() as conn:
        df = pd.read_sql_query(
            """
            SELECT
                personId,
                gameId,
                season_year,
                season_label,
                era_name,
                firstName,
                lastName,
                points,
                assists,
                reboundsTotal,
                fieldGoalsAttempted,
                freeThrowsAttempted,
                trueShootingPct
            FROM player_stats;
            """,
            conn,
        )

    if df.empty:
        return 0, 0

    season_bench = (
        df.groupby(["season_year", "season_label", "era_name"], as_index=False)
        .agg(
            total_player_games=("gameId", "count"),
            avg_points=("points", "mean"),
            avg_assists=("assists", "mean"),
            avg_rebounds=("reboundsTotal", "mean"),
            total_points=("points", "sum"),
            total_fga=("fieldGoalsAttempted", "sum"),
            total_fta=("freeThrowsAttempted", "sum"),
        )
    )
    season_bench["season_ts_pct"] = _safe_round(
        _compute_ts_pct(
            season_bench["total_points"],
            season_bench["total_fga"],
            season_bench["total_fta"],
        ),
        4,
    )

    merged = df.merge(
        season_bench[
            ["season_year", "avg_points", "avg_assists", "avg_rebounds", "season_ts_pct"]
        ],
        on="season_year",
        how="left",
    )

    overall_pts = max(float(pd.to_numeric(df["points"], errors="coerce").mean()), 1.0)
    overall_ast = max(float(pd.to_numeric(df["assists"], errors="coerce").mean()), 0.1)
    overall_reb = max(float(pd.to_numeric(df["reboundsTotal"], errors="coerce").mean()), 0.1)

    pts_denom = pd.to_numeric(merged["avg_points"], errors="coerce").replace(0, pd.NA)
    ast_denom = pd.to_numeric(merged["avg_assists"], errors="coerce").replace(0, pd.NA)
    reb_denom = pd.to_numeric(merged["avg_rebounds"], errors="coerce").replace(0, pd.NA)

    merged["points_adj"] = _safe_round(
        pd.to_numeric(merged["points"], errors="coerce") * (overall_pts / pts_denom),
        2,
    )
    merged["assists_adj"] = _safe_round(
        pd.to_numeric(merged["assists"], errors="coerce") * (overall_ast / ast_denom),
        2,
    )
    merged["rebounds_adj"] = _safe_round(
        pd.to_numeric(merged["reboundsTotal"], errors="coerce") * (overall_reb / reb_denom),
        2,
    )
    merged["ts_pct_diff"] = _safe_round(
        pd.to_numeric(merged["trueShootingPct"], errors="coerce")
        - pd.to_numeric(merged["season_ts_pct"], errors="coerce"),
        4,
    )

    bench_cols = [
        "season_year",
        "season_label",
        "era_name",
        "total_player_games",
        "avg_points",
        "avg_assists",
        "avg_rebounds",
        "season_ts_pct",
    ]
    adj_cols = [
        "personId",
        "gameId",
        "season_year",
        "season_label",
        "era_name",
        "firstName",
        "lastName",
        "points_adj",
        "assists_adj",
        "rebounds_adj",
        "ts_pct_diff",
    ]

    bench_clean = season_bench[bench_cols].copy()
    for col in ["avg_points", "avg_assists", "avg_rebounds", "season_ts_pct"]:
        bench_clean[col] = _safe_round(bench_clean[col], 4)
    bench_clean = bench_clean.astype(object).where(pd.notna(bench_clean), None)

    adj_clean = merged[adj_cols].astype(object)
    adj_clean = adj_clean.where(pd.notna(adj_clean), None)

    with get_connection() as conn:
        conn.execute("DELETE FROM era_adjusted_stats;")
        conn.execute("DELETE FROM season_benchmarks;")
        conn.executemany(
            f"""
            INSERT INTO season_benchmarks ({", ".join(bench_cols)})
            VALUES ({", ".join(["?"] * len(bench_cols))});
            """,
            bench_clean.itertuples(index=False, name=None),
        )
        conn.executemany(
            f"""
            INSERT INTO era_adjusted_stats ({", ".join(adj_cols)})
            VALUES ({", ".join(["?"] * len(adj_cols))});
            """,
            adj_clean.itertuples(index=False, name=None),
        )
        conn.commit()

    return len(bench_clean), len(adj_clean)


if __name__ == "__main__":
    seasons_cnt, rows_cnt = rebuild_era_adjusted_stats()
    print(f"Built {seasons_cnt} season benchmarks and {rows_cnt:,} era-adjusted rows.")
