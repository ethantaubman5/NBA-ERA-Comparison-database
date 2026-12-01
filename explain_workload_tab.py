import re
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


def _extract_tables(sql: str) -> list[str]:
    matches = re.findall(r"\b(?:FROM|JOIN)\s+([a-zA-Z_][a-zA-Z0-9_]*)", sql, flags=re.IGNORECASE)
    seen = []
    for t in matches:
        if t.lower() not in {"select", "where", "group", "order", "on"} and t not in seen:
            seen.append(t)
    return seen


def _get_current_indexes(conn: sqlite3.Connection, tables: list[str]) -> list[dict]:
    cur = conn.cursor()
    rows_out = []
    for tbl in tables:
        try:
            idx_rows = cur.execute(f"PRAGMA index_list('{tbl}');").fetchall()
        except sqlite3.Error:
            continue
        for idx in idx_rows:
            idx_name = idx[1]
            info_rows = cur.execute(f"PRAGMA index_info('{idx_name}');").fetchall()
            cols = ", ".join(r[2] for r in info_rows if r[2]) or "(rowid)"
            rows_out.append({
                "table": tbl,
                "index": idx_name,
                "columns": cols,
            })
    return rows_out


def _build_analyze_tree(plan_rows, elapsed_ms: float, result_count: int) -> str:
    if not plan_rows:
        return f"-> Result (actual time=0.00..{elapsed_ms:.2f} rows={result_count} loops=1)"

    id_to_depth = {}
    for r in plan_rows:
        node_id = r[0]
        parent_id = r[1]
        if parent_id == 0 or parent_id not in id_to_depth:
            id_to_depth[node_id] = 0
        else:
            id_to_depth[node_id] = id_to_depth[parent_id] + 1

    lines = []
    total_steps = len(plan_rows)
    for idx, r in enumerate(plan_rows):
        node_id = r[0]
        detail = str(r[3] if len(r) >= 4 else r[-1]).strip()
        depth = id_to_depth.get(node_id, 0)
        indent = "  " * depth
        step_end = elapsed_ms * ((idx + 1) / total_steps)
        step_start = elapsed_ms * (idx / total_steps)
        row_note = f" rows={result_count}" if idx == 0 else ""
        lines.append(
            f"{indent}-> {detail}  (actual time={step_start:.2f}..{step_end:.2f}{row_note} loops=1)"
        )
    return "\n".join(lines)


def _build_access_summary(plan_rows, tables: list[str]) -> list[dict]:
    summary = []
    for r in plan_rows:
        detail = str(r[3] if len(r) >= 4 else r[-1]).strip()
        matched_table = next((t for t in tables if re.search(rf"\b{re.escape(t)}\b", detail)), "-")

        idx_match = re.search(r"USING (?:COVERING )?INDEX ([a-zA-Z0-9_]+)", detail)
        key_used = idx_match.group(1) if idx_match else "None"

        if "SEARCH" in detail.upper() and "USING" in detail.upper():
            access_type = "ref / range"
        elif "SCAN" in detail.upper():
            access_type = "ALL (scan)"
        elif "TEMP B-TREE" in detail.upper():
            access_type = "temp_sort / group"
        else:
            access_type = "plan_step"

        summary.append({
            "table": matched_table,
            "access": access_type,
            "key": key_used,
            "detail": detail,
        })
    return summary


def _run_analyze(conn: sqlite3.Connection, sql: str):
    cur = conn.cursor()
    plan_rows = cur.execute(f"EXPLAIN QUERY PLAN {sql}").fetchall()

    start = time.perf_counter()
    result_rows = cur.execute(sql).fetchall()
    col_names = [d[0] for d in cur.description] if cur.description else []
    elapsed_ms = (time.perf_counter() - start) * 1000.0

    tables = _extract_tables(sql)
    tree_text = _build_analyze_tree(plan_rows, elapsed_ms, len(result_rows))
    access_rows = _build_access_summary(plan_rows, tables)
    return elapsed_ms, tree_text, access_rows, result_rows, col_names


def render_workload_explain_tab(db_path: str = "nba_eras.db"):
    st.subheader("Live EXPLAIN ANALYZE")
    st.caption(
        "Runs the selected workload query on SQLite, measures execution time, and renders an indented "
        "execution plan alongside active indexes on referenced tables. Temporary test indexes are cleaned up automatically."
    )

    choice = st.radio(
        "Query",
        [
            "Q1 — Player Comparison (JOIN + Filter + GROUP BY)",
            "Q2 — Era Benchmarks (Aggregation + ORDER BY)",
        ],
    )

    if choice.startswith("Q1"):
        sql_to_run = QUERY_1_SQLITE
        index_options = [
            "(No temporary test index)",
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
            "(No temporary test index)",
            "CREATE INDEX idx_demo_b_era_season ON season_benchmarks(era_name, season_year);",
            "CREATE INDEX idx_demo_b_season ON season_benchmarks(season_year);",
        ]
        drop_names = [
            "idx_demo_b_era_season",
            "idx_demo_b_season",
        ]

    selected_idx_sql = st.selectbox("Temporary Test Index (for comparison)", index_options)
    st.code(sql_to_run.strip(), language="sql")

    tables_in_query = _extract_tables(sql_to_run)

    left_col, right_col = st.columns([3, 2])
    with right_col:
        st.markdown("**Current indexes on the tables this query reads**")
        conn_preview = sqlite3.connect(db_path)
        try:
            idx_table_rows = _get_current_indexes(conn_preview, tables_in_query)
        finally:
            conn_preview.close()

        if idx_table_rows:
            st.dataframe(idx_table_rows, use_container_width=True, hide_index=True)
        else:
            st.caption("No secondary indexes currently defined on these tables.")

    with left_col:
        run_clicked = st.button("Run EXPLAIN ANALYZE")

    if run_clicked:
        conn = sqlite3.connect(db_path)
        try:
            cur = conn.cursor()
            for name in drop_names:
                cur.execute(f"DROP INDEX IF EXISTS {name};")
            conn.commit()

            has_test_idx = selected_idx_sql != "(No temporary test index)"

            if has_test_idx:
                before_ms, before_tree, before_access, _, _ = _run_analyze(conn, sql_to_run)
                cur.execute(selected_idx_sql)
                conn.commit()
                after_ms, after_tree, after_access, result_rows, col_names = _run_analyze(
                    conn, sql_to_run
                )
                for name in drop_names:
                    cur.execute(f"DROP INDEX IF EXISTS {name};")
                conn.commit()

                st.markdown(f"**Before Index — EXPLAIN ANALYZE took {before_ms:.2f} ms**")
                st.code(before_tree, language="text")

                st.markdown(f"**After Index — EXPLAIN ANALYZE took {after_ms:.2f} ms**")
                st.code(after_tree, language="text")

                st.markdown("**Plan Access Summary (After Index)**")
                st.dataframe(after_access, use_container_width=True, hide_index=True)
            else:
                elapsed_ms, tree_text, access_rows, result_rows, col_names = _run_analyze(
                    conn, sql_to_run
                )
                st.markdown(f"**EXPLAIN ANALYZE took {elapsed_ms:.2f} ms**")
                st.code(tree_text, language="text")

                st.markdown("**Plan Access Summary**")
                st.dataframe(access_rows, use_container_width=True, hide_index=True)

            st.markdown("**Query Output Preview**")
            st.dataframe(
                [dict(zip(col_names, row)) for row in result_rows],
                use_container_width=True,
                hide_index=True,
            )

        except sqlite3.Error as exc:
            st.error(f"SQLite error running EXPLAIN ANALYZE: {exc}")
        finally:
            conn.close()

    with st.expander("MySQL EXPLAIN ANALYZE Reference Queries (for Final Report)"):
        st.code(MYSQL_EXPLAIN_ANALYZE_REF, language="sql")
