import sqlite3
import mysql.connector
import pandas as pd

SQLITE_PATH = "nba_eras.db"
MYSQL_CONFIG = {
    "host": "localhost",
    "port": 3306,
    "user": "root",
    "password": "",  # <-- put your MySQL root password here
    "database": "nba_eras",
}

TABLES = ["player_stats", "era_adjusted_stats", "season_benchmarks"]


def sqlite_to_mysql():
    s_conn = sqlite3.connect(SQLITE_PATH)
    m_conn = mysql.connector.connect(**MYSQL_CONFIG)
    m_cur = m_conn.cursor()

    try:
        m_cur.execute("SET FOREIGN_KEY_CHECKS = 0;")
        for tbl in TABLES:
            df = pd.read_sql_query(f"SELECT * FROM {tbl};", s_conn)
            print(f"Read {len(df):,} rows from SQLite table '{tbl}'.")

            if df.empty:
                continue

            # Build MySQL table dynamically using SQLite/pandas dtypes
            col_defs = []
            for col in df.columns:
                dtype = str(df[col].dtype)
                if "int" in dtype:
                    col_defs.append(f"`{col}` BIGINT NULL")
                elif "float" in dtype:
                    col_defs.append(f"`{col}` DOUBLE NULL")
                else:
                    col_defs.append(f"`{col}` TEXT NULL")

            m_cur.execute(f"DROP TABLE IF EXISTS `{tbl}`;")
            m_cur.execute(f"CREATE TABLE `{tbl}` ({', '.join(col_defs)});")

            clean_df = df.astype(object).where(pd.notna(df), None)
            placeholders = ", ".join(["%s"] * len(df.columns))
            col_list = ", ".join(f"`{c}`" for c in df.columns)
            insert_sql = f"INSERT INTO `{tbl}` ({col_list}) VALUES ({placeholders})"

            rows = list(clean_df.itertuples(index=False, name=None))
            batch_size = 5000
            for i in range(0, len(rows), batch_size):
                m_cur.executemany(insert_sql, rows[i : i + batch_size])
                m_conn.commit()

            print(f"Loaded {len(rows):,} rows into MySQL `{MYSQL_CONFIG['database']}.{tbl}`.")

        m_cur.execute("SET FOREIGN_KEY_CHECKS = 1;")
        m_conn.commit()
    finally:
        m_cur.close()
        m_conn.close()
        s_conn.close()


if __name__ == "__main__":
    sqlite_to_mysql()
