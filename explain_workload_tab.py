import sqlite3
import time
import streamlit as st

QUERY_1_SQLITE = """
SELECT
    p.personId,
    TRIM(COALESCE(p.firstName, '') || ' ' || COALESCE(p.lastName, '')) AS player_name,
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
"""

QUERY_2_SQLITE = """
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
"""

MYSQL_EXPLAIN_ANALYZE_REF = """-- 1. Multi-table JOIN + filter + GROUP BY aggregation (player comparison query)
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
ORDER BY start_year;"""

def _format_plan(rows):
    return [
        {"Query Plan Step": r[3] if len(r) >= 4 else " | ".join(str(x) for x in r)}
        for r in rows
    ]

def _format_explain_steps(rows, cols):
    steps = []
    for idx, r in enumerate(rows, start=1):
        row_dict = dict(zip(cols, r))
        opcode = str(row_dict.get("opcode", "")).strip()
        p4 = str(row_dict.get("p4", "")).strip()
        comment = str(row_dict.get("comment", "")).strip()

        parts = [f"Step {idx}: {opcode or 'Instruction'}"]
        if p4:
            parts.append(f"arg={p4}")
        if comment:
            parts.append(f"({comment})")
        steps.append(" — ".join(parts))
    return steps

def _run_benchmark(conn: sqlite3.Connection, sql: str):
    cur = conn.cursor()
    plan_rows = cur.execute(f"EXPLAIN QUERY PLAN {sql}").fetchall()

    explain_rows = cur.execute(f"EXPLAIN {sql}").fetchall()
    explain_cols = [d[0] for d in cur.description] if cur.description else []
    explain_steps = _format_explain_steps(explain_rows, explain_cols)

    start = time.perf_counter()
    result_rows = cur.execute(sql).fetchall()
    col_names = [d[0] for d in cur.description] if cur.description else []
    elapsed_ms = (time.perf_counter() - start) * 1000.0

    return _format_plan(plan_rows), explain_steps, elapsed_ms, result_rows, col_names

def render_workload_explain_tab(db_path: str = "nba_eras.db"):
    st.subheader("Query Plan & Index Experiment (Workload Queries 1 & 2)")
    st.caption(
        "Runs SQLite EXPLAIN QUERY PLAN, step-formatted EXPLAIN instructions, and execution timing "
        "before and after creating a test index, then drops the temporary index automatically."
    )

    choice = st.radio(
        "Select Workload Query",
        [
            "1. Multi-table JOIN + Filter + GROUP BY (Player Comparison)",
            "2. Era Aggregation + ORDER BY (Season Benchmarks)",
        ],
    )

    if choice.startswith("1."):
        sql_to_run = QUERY_1_SQLITE
        index_options = [
            "CREATE INDEX idx_demo_p_person_gametype ON player_stats(personId, gameType);",
            "CREATE INDEX idx_demo_e_person_game ON era_adjusted_stats(personId, gameId);",
            "CREATE INDEX idx_demo_p_season ON player_stats(season_year);",
        ]
        drop_names = [
            "idx_demo_p_person_gametype",
            "idx_demo_e_person_game",
            "idx_demo_p_season",
        ]
    else:
        sql_to_run = QUERY_2_SQLITE
        index_options = [
            "CREATE INDEX idx_demo_b_era_season ON season_benchmarks(era_name, season_year);",
            "CREATE INDEX idx_demo_b_season ON season_benchmarks(season_year);",
        ]
        drop_names = [
            "idx_demo_b_era_season",
            "idx_demo_b_season",
        ]

    create_idx_sql = st.selectbox("Test Index to Create & Compare", index_options)
    st.code(sql_to_run.strip(), language="sql")

    if st.button("Run Before vs. After Index Comparison"):
        conn = sqlite3.connect(db_path)
        try:
            cur = conn.cursor()

            for idx_name in drop_names:
                cur.execute(f"DROP INDEX IF EXISTS {idx_name};")
            conn.commit()

            before_plan, before_steps, before_ms, before_rows, col_names = _run_benchmark(
                conn, sql_to_run
            )

            cur.execute(create_idx_sql)
            conn.commit()

            after_plan, after_steps, after_ms, after_rows, _ = _run_benchmark(
                conn, sql_to_run
            )

            for idx_name in drop_names:
                cur.execute(f"DROP INDEX IF EXISTS {idx_name};")
            conn.commit()

            c1, c2 = st.columns(2)
            with c1:
                st.markdown("### Before Index")
                st.metric("Execution Time", f"{before_ms:.2f} ms")
                st.dataframe(before_plan, use_container_width=True, hide_index=True)

            with c2:
                st.markdown("### After Index")
                st.metric("Execution Time", f"{after_ms:.2f} ms")
                st.dataframe(after_plan, use_container_width=True, hide_index=True)

            st.markdown("### Query Output Preview")
            st.dataframe(
                [dict(zip(col_names, row)) for row in after_rows],
                use_container_width=True,
                hide_index=True,
            )

            with st.expander("Step-by-Step EXPLAIN Instructions (Before vs. After Index)"):
                e1, e2 = st.columns(2)
                with e1:
                    st.markdown("**Before Index (`EXPLAIN` Steps)**")
                    for line in before_steps:
                        st.text(line)
                with e2:
                    st.markdown("**After Index (`EXPLAIN` Steps)**")
                    for line in after_steps:
                        st.text(line)

        except sqlite3.Error as exc:
            st.error(f"SQLite error running query: {exc}")
        finally:
            conn.close()

    with st.expander("Original MySQL EXPLAIN ANALYZE Queries (for Final Report)"):
        st.code(MYSQL_EXPLAIN_ANALYZE_REF, language="sql")
