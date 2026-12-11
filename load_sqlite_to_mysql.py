import os
import sqlite3
import mysql.connector
import pandas as pd

SQLITE_PATH = "nba_eras.db"
MYSQL_CONFIG = {
    "host": "localhost",
    "port": 3306,
    "user": "root",
    "password": os.getenv("MYSQL_PASSWORD", ""),
    "database": "nba_eras",
}

LOAD_ORDER = ["season_benchmarks", "player_stats", "era_adjusted_stats"]

MYSQL_DDL = {
    "season_benchmarks": """
        CREATE TABLE season_benchmarks (
            season_year INT NOT NULL,
            season_label VARCHAR(32) NOT NULL,
            era_name VARCHAR(100) NOT NULL,
            total_player_games BIGINT NOT NULL,
            avg_points DOUBLE NULL,
            avg_assists DOUBLE NULL,
            avg_rebounds DOUBLE NULL,
            season_ts_pct DOUBLE NULL,
            PRIMARY KEY (season_year),
            KEY idx_season_benchmarks_era_season (era_name, season_year)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
    """,
    "player_stats": """
        CREATE TABLE player_stats (
            personId BIGINT NOT NULL,
            gameId BIGINT NOT NULL,
            season_year INT NOT NULL,
            season_label VARCHAR(32) NOT NULL,
            era_name VARCHAR(100) NOT NULL,
            firstName VARCHAR(100) NULL,
            lastName VARCHAR(100) NULL,
            playerteamCity VARCHAR(100) NULL,
            playerteamName VARCHAR(100) NULL,
            opponentteamCity VARCHAR(100) NULL,
            opponentteamName VARCHAR(100) NULL,
            gameType VARCHAR(50) NULL,
            gameDateTimeEst VARCHAR(64) NULL,
            win BIGINT NULL,
            home BIGINT NULL,
            numMinutes DOUBLE NULL,
            points BIGINT NULL,
            assists BIGINT NULL,
            blocks BIGINT NULL,
            steals BIGINT NULL,
            fieldGoalsAttempted BIGINT NULL,
            fieldGoalsMade BIGINT NULL,
            fieldGoalsPercentage DOUBLE NULL,
            threePointersAttempted BIGINT NULL,
            threePointersMade BIGINT NULL,
            threePointersPercentage DOUBLE NULL,
            freeThrowsAttempted BIGINT NULL,
            freeThrowsMade BIGINT NULL,
            freeThrowsPercentage DOUBLE NULL,
            reboundsDefensive BIGINT NULL,
            reboundsOffensive BIGINT NULL,
            reboundsTotal BIGINT NULL,
            foulsPersonal BIGINT NULL,
            turnovers BIGINT NULL,
            plusMinusPoints DOUBLE NULL,
            trueShootingPct DOUBLE NULL,
            PRIMARY KEY (personId, gameId),
            KEY idx_player_stats_person_gametype (personId, gameType),
            KEY idx_player_stats_season_year (season_year),
            CONSTRAINT fk_player_stats_season
                FOREIGN KEY (season_year) REFERENCES season_benchmarks (season_year)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
    """,
    "era_adjusted_stats": """
        CREATE TABLE era_adjusted_stats (
            personId BIGINT NOT NULL,
            gameId BIGINT NOT NULL,
            season_year INT NOT NULL,
            season_label VARCHAR(32) NOT NULL,
            era_name VARCHAR(100) NOT NULL,
            firstName VARCHAR(100) NULL,
            lastName VARCHAR(100) NULL,
            points_adj DOUBLE NULL,
            assists_adj DOUBLE NULL,
            rebounds_adj DOUBLE NULL,
            ts_pct_diff DOUBLE NULL,
            PRIMARY KEY (personId, gameId),
            KEY idx_era_adjusted_era_name (era_name),
            CONSTRAINT fk_era_adjusted_player_game
                FOREIGN KEY (personId, gameId) REFERENCES player_stats (personId, gameId)
                ON DELETE CASCADE,
            CONSTRAINT fk_era_adjusted_season
                FOREIGN KEY (season_year) REFERENCES season_benchmarks (season_year)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
    """,
}


def sqlite_to_mysql(batch_size: int = 5000) -> None:
    s_conn = sqlite3.connect(SQLITE_PATH)
    m_conn = mysql.connector.connect(**MYSQL_CONFIG)
    m_cur = m_conn.cursor()

    try:
        m_cur.execute("SET FOREIGN_KEY_CHECKS = 0;")
        for tbl in reversed(LOAD_ORDER):
            m_cur.execute(f"DROP TABLE IF EXISTS `{tbl}`;")

        for tbl in LOAD_ORDER:
            m_cur.execute(MYSQL_DDL[tbl])

        m_cur.execute("SET FOREIGN_KEY_CHECKS = 1;")
        m_conn.commit()

        for tbl in LOAD_ORDER:
            df = pd.read_sql_query(f"SELECT * FROM `{tbl}`;", s_conn)
            print(f"Read {len(df):,} rows from SQLite table '{tbl}'.")

            if df.empty:
                continue

            clean_df = df.astype(object).where(pd.notna(df), None)
            placeholders = ", ".join(["%s"] * len(df.columns))
            col_list = ", ".join(f"`{c}`" for c in df.columns)
            insert_sql = f"INSERT INTO `{tbl}` ({col_list}) VALUES ({placeholders})"

            rows = list(clean_df.itertuples(index=False, name=None))
            for i in range(0, len(rows), batch_size):
                m_cur.executemany(insert_sql, rows[i : i + batch_size])
                m_conn.commit()

            print(f"Loaded {len(rows):,} rows into MySQL `{MYSQL_CONFIG['database']}.{tbl}`.")
    finally:
        m_cur.close()
        m_conn.close()
        s_conn.close()


if __name__ == "__main__":
    sqlite_to_mysql()
