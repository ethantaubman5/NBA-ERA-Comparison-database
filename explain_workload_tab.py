import re
import streamlit as st

try:
    import mysql.connector
    from mysql.connector import Error as MySQLError
except ImportError:
    mysql = None
    MySQLError = Exception


QUERY_1_MYSQL = """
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
GROUP BY p.personId, player_name
"""

QUERY_2_MYSQL = """
SELECT
    era_name,
    MIN(season_year) AS start_year,
    MAX(season_year) AS end_year,
    SUM(total_player_games) AS player_games,
    ROUND(AVG(avg_points), 2) AS era_avg_ppg,
    ROUND(AVG(season_ts_pct) * 100.0, 2) AS era_ts_pct
FROM season_benchmarks
GROUP BY era_name
ORDER BY start_year
"""


def _normalize_mysql_target(host: object, database: object) -> tuple[str, str]:
    clean_host = str(host).strip() if host is not None else ""
    clean_db = str(database).strip() if database is not None else ""

    if clean_host.lower() == "nba_eras" and clean_db.lower() != "nba_eras":
        return "localhost", "nba_eras"
    if not clean_host or clean_host.lower() == "nba_eras":
        clean_host = "localhost"
    if not clean_db:
        clean_db = "nba_eras"
    return clean_host, clean_db


def _connect_mysql(host: str, port: int, user: str, password: str, database: str):
    resolved_host, resolved_db = _normalize_mysql_target(host, database)
    return mysql.connector.connect(
        host=resolved_host,
        port=int(port),
        user=str(user).strip() or "root",
        password=password or "",
        database=resolved_db,
    )


def _extract_tables(sql: str) -> list[str]:
    matches = re.findall(
        r"\b(?:FROM|JOIN)\s+([a-zA-Z_][a-zA-Z0-9_]*)", sql, flags=re.IGNORECASE
    )
    seen = []
    for t in matches:
        if t.lower() not in {"select", "where", "group", "order", "on"} and t not in seen:
            seen.append(t)
    return seen


def _get_current_indexes(cursor, db_name: str, tables: list[str]) -> list[dict]:
    if not tables:
        return []
    placeholders = ", ".join(["%s"] * len(tables))
    sql = f"""
        SELECT
            TABLE_NAME AS `table`,
            INDEX_NAME AS `index`,
            GROUP_CONCAT(COLUMN_NAME ORDER BY SEQ_IN_INDEX SEPARATOR ', ') AS `columns`
        FROM information_schema.STATISTICS
        WHERE TABLE_SCHEMA = %s
          AND TABLE_NAME IN ({placeholders})
        GROUP BY TABLE_NAME, INDEX_NAME
        ORDER BY TABLE_NAME, INDEX_NAME
    """
    cursor.execute(sql, [db_name, *tables])
    cols = [d[0] for d in cursor.description]
    return [dict(zip(cols, row)) for row in cursor.fetchall()]


def _run_mysql_explain_analyze(cursor, sql: str) -> str:
    clean_sql = sql.strip().rstrip(";")
    cursor.execute(f"EXPLAIN ANALYZE {clean_sql}")
    rows = cursor.fetchall()
    return "\n".join(str(row[0]) for row in rows if row and row[0] is not None)


def _run_mysql_query(cursor, sql: str):
    clean_sql = sql.strip().rstrip(";")
    cursor.execute(clean_sql)
    rows = cursor.fetchall()
    col_names = [d[0] for d in cursor.description] if cursor.description else []
    return rows, col_names


def _drop_index_if_exists(cursor, table_name: str, index_name: str):
    cursor.execute(
        """
        SELECT COUNT(*)
        FROM information_schema.STATISTICS
        WHERE TABLE_SCHEMA = DATABASE()
          AND TABLE_NAME = %s
          AND INDEX_NAME = %s
        """,
        (table_name, index_name),
    )
    exists = cursor.fetchone()[0] > 0
    if exists:
        cursor.execute(f"DROP INDEX `{index_name}` ON `{table_name}`")


def render_workload_explain_tab(
    host: str = "localhost",
    port: int = 3306,
    user: str = "root",
    password: str = "",
    database: str = "nba_eras",
):
    st.subheader("Live MySQL EXPLAIN ANALYZE")
    st.caption(
        "Executes real MySQL EXPLAIN ANALYZE on the selected workload query, tests temporary indexes, "
        "and cleans up temporary indexes automatically."
    )

    if mysql is None:
        st.error("Install `mysql-connector-python` first (`pip install mysql-connector-python`).")
        return

    safe_host, safe_database = _normalize_mysql_target(host, database)

    with st.expander("MySQL Connection Settings", expanded=not bool(password)):
        c1, c2, c3 = st.columns(3)
        raw_db_host = c1.text_input("Host", value=safe_host)
        db_port = c2.number_input("Port", value=int(port), min_value=1, max_value=65535)
        raw_db_name = c3.text_input("Database", value=safe_database)

        c4, c5 = st.columns(2)
        db_user = c4.text_input("User", value=user)
        db_password = c5.text_input("Password", value=password, type="password")

    db_host, db_name = _normalize_mysql_target(raw_db_host, raw_db_name)

    choice = st.radio(
        "Query",
        [
            "Q1 — Player Comparison (JOIN + Filter + GROUP BY)",
            "Q2 — Era Benchmarks (Aggregation + ORDER BY)",
        ],
    )

    if choice.startswith("Q1"):
        sql_to_run = QUERY_1_MYSQL
        index_options = [
            "(No temporary test index)",
            "CREATE INDEX idx_demo_p_person_gametype ON player_stats(personId, gameType(32));",
            "CREATE INDEX idx_demo_e_person_game ON era_adjusted_stats(personId, gameId);",
            "CREATE INDEX idx_demo_p_season ON player_stats(season_year);",
        ]
        demo_targets = [
            ("player_stats", "idx_demo_p_person_gametype"),
            ("era_adjusted_stats", "idx_demo_e_person_game"),
            ("player_stats", "idx_demo_p_season"),
        ]
    else:
        sql_to_run = QUERY_2_MYSQL
        index_options = [
            "(No temporary test index)",
            "CREATE INDEX idx_demo_b_era_season ON season_benchmarks(era_name(32), season_year);",
            "CREATE INDEX idx_demo_b_season ON season_benchmarks(season_year);",
        ]
        demo_targets = [
            ("season_benchmarks", "idx_demo_b_era_season"),
            ("season_benchmarks", "idx_demo_b_season"),
        ]

    selected_idx_sql = st.selectbox("Temporary Test Index (for comparison)", index_options)
    st.code(sql_to_run.strip(), language="sql")

    tables_in_query = _extract_tables(sql_to_run)
    left_col, right_col = st.columns([3, 2])

    with right_col:
        st.markdown("**Current indexes on referenced tables**")
        try:
            conn_prev = _connect_mysql(
                host=db_host,
                port=int(db_port),
                user=db_user,
                password=db_password,
                database=db_name,
            )
            try:
                cur_prev = conn_prev.cursor()
                idx_rows = _get_current_indexes(cur_prev, db_name, tables_in_query)
                cur_prev.close()
            finally:
                conn_prev.close()

            if idx_rows:
                st.dataframe(idx_rows, use_container_width=True, hide_index=True)
            else:
                st.caption("No indexes found on these tables.")
        except MySQLError as exc:
            st.caption(f"Connect to MySQL to view indexes ({exc}).")

    with left_col:
        run_clicked = st.button("Run EXPLAIN ANALYZE")

    if run_clicked:
        try:
            conn = _connect_mysql(
                host=db_host,
                port=int(db_port),
                user=db_user,
                password=db_password,
                database=db_name,
            )
            try:
                cur = conn.cursor()
                for tbl, idx_name in demo_targets:
                    _drop_index_if_exists(cur, tbl, idx_name)
                conn.commit()

                has_test_idx = selected_idx_sql != "(No temporary test index)"

                if has_test_idx:
                    before_tree = _run_mysql_explain_analyze(cur, sql_to_run)

                    cur.execute(selected_idx_sql.rstrip(";"))
                    conn.commit()

                    after_tree = _run_mysql_explain_analyze(cur, sql_to_run)
                    result_rows, col_names = _run_mysql_query(cur, sql_to_run)

                    for tbl, idx_name in demo_targets:
                        _drop_index_if_exists(cur, tbl, idx_name)
                    conn.commit()

                    st.markdown("**Before Index — MySQL EXPLAIN ANALYZE**")
                    st.code(before_tree, language="text")

                    st.markdown("**After Index — MySQL EXPLAIN ANALYZE**")
                    st.code(after_tree, language="text")
                else:
                    plan_tree = _run_mysql_explain_analyze(cur, sql_to_run)
                    result_rows, col_names = _run_mysql_query(cur, sql_to_run)

                    st.markdown("**MySQL EXPLAIN ANALYZE**")
                    st.code(plan_tree, language="text")

                st.markdown("**Query Output Preview**")
                st.dataframe(
                    [dict(zip(col_names, row)) for row in result_rows],
                    use_container_width=True,
                    hide_index=True,
                )
                cur.close()
            finally:
                conn.close()
        except MySQLError as exc:
            st.error(f"MySQL error running EXPLAIN ANALYZE: {exc}")
