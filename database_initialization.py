from pathlib import Path
import sqlite3
import pandas as pd
from config import (
    BASE_DIR,
    CANDIDATE_RAW_FILES,
    DB_PATH,
    RAW_CSV_PATH,
    SCHEMA_PATH,
    START_SEASON_YEAR,
)

COUNTING_INT_COLS = [
    "points",
    "assists",
    "blocks",
    "steals",
    "fieldGoalsAttempted",
    "fieldGoalsMade",
    "threePointersAttempted",
    "threePointersMade",
    "freeThrowsAttempted",
    "freeThrowsMade",
    "reboundsDefensive",
    "reboundsOffensive",
    "reboundsTotal",
    "foulsPersonal",
    "turnovers",
]

FLAG_INT_COLS = ["win", "home"]

FLOAT_COLS = [
    "numMinutes",
    "fieldGoalsPercentage",
    "threePointersPercentage",
    "freeThrowsPercentage",
    "plusMinusPoints",
]

TEXT_COLS = [
    "firstName",
    "lastName",
    "playerteamCity",
    "playerteamName",
    "opponentteamCity",
    "opponentteamName",
    "gameType",
    "gameDateTimeEst",
]


def get_connection() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def _resolve_raw_csv() -> Path:
    if RAW_CSV_PATH.exists():
        return RAW_CSV_PATH
    for path in CANDIDATE_RAW_FILES:
        if path.exists():
            return path
    raw_dir = BASE_DIR / "data" / "raw"
    csvs = list(raw_dir.glob("*.csv")) if raw_dir.exists() else []
    if csvs:
        return csvs[0]
    raise FileNotFoundError(f"Place your CSV inside {raw_dir}")


def _derive_season_year(dt_series: pd.Series) -> pd.Series:
    return dt_series.dt.year.where(dt_series.dt.month >= 10, dt_series.dt.year - 1)


def _assign_era(season_year: int) -> str:
    y = int(season_year)
    start = START_SEASON_YEAR + ((y - START_SEASON_YEAR) // 10) * 10
    return f"{start}-{start + 9}"


def _compute_ts_pct(points: pd.Series, fga: pd.Series, fta: pd.Series) -> pd.Series:
    denom = 2.0 * (fga.astype("float64") + 0.44 * fta.astype("float64"))
    ts = points.astype("float64") / denom.where(denom > 0)
    return ts.clip(lower=0.0, upper=1.5).round(4)


def initialize_database(csv_path: Path | None = None) -> int:
    sql_script = SCHEMA_PATH.read_text(encoding="utf-8")
    with get_connection() as conn:
        conn.executescript(sql_script)

    source_csv = csv_path or _resolve_raw_csv()
    df = pd.read_csv(source_csv, low_memory=False)

    for col in TEXT_COLS:
        if col in df.columns:
            df[col] = (
                df[col]
                .astype("string")
                .str.strip()
                .replace({"": None, "nan": None, "None": None, "NULL": None})
            )

    dt_est = (
        pd.to_datetime(df["gameDateTimeEst"], format="mixed", errors="coerce")
        if "gameDateTimeEst" in df.columns
        else pd.Series(pd.NaT, index=df.index)
    )
    dt_fallback = (
        pd.to_datetime(df["gameDate"], format="mixed", errors="coerce")
        if "gameDate" in df.columns
        else pd.Series(pd.NaT, index=df.index)
    )
    game_dt = dt_est.fillna(dt_fallback)
    if getattr(game_dt.dt, "tz", None) is not None:
        game_dt = game_dt.dt.tz_convert(None)

    df["season_year"] = _derive_season_year(game_dt)
    df["personId"] = pd.to_numeric(df["personId"], errors="coerce")
    df["gameId"] = pd.to_numeric(df["gameId"], errors="coerce")

    for col in COUNTING_INT_COLS + FLAG_INT_COLS + FLOAT_COLS:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")

    df = df.dropna(subset=["personId", "gameId", "season_year"]).copy()
    df = df.drop_duplicates(subset=["personId", "gameId"], keep="first").copy()

    df["personId"] = df["personId"].astype("int64")
    df["gameId"] = df["gameId"].astype("int64")
    df["season_year"] = df["season_year"].astype("int64")
    df = df[df["season_year"] >= START_SEASON_YEAR].copy()

    df["season_label"] = df["season_year"].apply(
        lambda y: f"{int(y)}-{str(int(y) + 1)[-2:]}"
    )
    df["era_name"] = df["season_year"].apply(_assign_era)

    for col in COUNTING_INT_COLS + FLAG_INT_COLS:
        if col in df.columns:
            df[col] = df[col].round()

    for col in COUNTING_INT_COLS:
        if col in df.columns:
            df.loc[df[col] < 0, col] = None

    df["trueShootingPct"] = _compute_ts_pct(
        df["points"], df["fieldGoalsAttempted"], df["freeThrowsAttempted"]
    )

    target_cols = [
        "personId",
        "gameId",
        "season_year",
        "season_label",
        "era_name",
        "firstName",
        "lastName",
        "playerteamCity",
        "playerteamName",
        "opponentteamCity",
        "opponentteamName",
        "gameType",
        "gameDateTimeEst",
        "win",
        "home",
        "numMinutes",
        "points",
        "assists",
        "blocks",
        "steals",
        "fieldGoalsAttempted",
        "fieldGoalsMade",
        "fieldGoalsPercentage",
        "threePointersAttempted",
        "threePointersMade",
        "threePointersPercentage",
        "freeThrowsAttempted",
        "freeThrowsMade",
        "freeThrowsPercentage",
        "reboundsDefensive",
        "reboundsOffensive",
        "reboundsTotal",
        "foulsPersonal",
        "turnovers",
        "plusMinusPoints",
        "trueShootingPct",
    ]
    for col in target_cols:
        if col not in df.columns:
            df[col] = None

    clean_df = df[target_cols].astype(object)
    clean_df = clean_df.where(pd.notna(clean_df), None)

    with get_connection() as conn:
        conn.execute("DELETE FROM era_adjusted_stats;")
        conn.execute("DELETE FROM season_benchmarks;")
        conn.execute("DELETE FROM player_stats;")
        conn.executemany(
            f"""
            INSERT OR REPLACE INTO player_stats ({", ".join(target_cols)})
            VALUES ({", ".join(["?"] * len(target_cols))});
            """,
            clean_df.itertuples(index=False, name=None),
        )
        conn.commit()

    return len(clean_df)


if __name__ == "__main__":
    count = initialize_database()
    print(f"Loaded {count:,} player-game rows into {DB_PATH.name}.")
