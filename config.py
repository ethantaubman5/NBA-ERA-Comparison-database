from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
RAW_DATA_DIR = DATA_DIR / "raw"

DB_PATH = BASE_DIR / "nba_eras.db"
SCHEMA_PATH = BASE_DIR / "schema.sql"
RAW_CSV_PATH = RAW_DATA_DIR / "PlayerStatistics.csv"

CANDIDATE_RAW_FILES = [
    RAW_DATA_DIR / "PlayerStatistics.csv",
    RAW_DATA_DIR / "nba_player_statistics.csv",
    BASE_DIR / "PlayerStatistics.csv",
]

START_SEASON_YEAR = 1946

