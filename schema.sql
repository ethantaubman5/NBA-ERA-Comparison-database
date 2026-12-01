CREATE TABLE IF NOT EXISTS player_stats (
    personId INTEGER NOT NULL,
    gameId INTEGER NOT NULL,
    season_year INTEGER NOT NULL,
    season_label TEXT NOT NULL,
    era_name TEXT NOT NULL,
    firstName TEXT,
    lastName TEXT,
    playerteamCity TEXT,
    playerteamName TEXT,
    opponentteamCity TEXT,
    opponentteamName TEXT,
    gameType TEXT,
    gameDateTimeEst TEXT,
    win INTEGER,
    home INTEGER,
    numMinutes REAL,
    points INTEGER,
    assists INTEGER,
    blocks INTEGER,
    steals INTEGER,
    fieldGoalsAttempted INTEGER,
    fieldGoalsMade INTEGER,
    fieldGoalsPercentage REAL,
    threePointersAttempted INTEGER,
    threePointersMade INTEGER,
    threePointersPercentage REAL,
    freeThrowsAttempted INTEGER,
    freeThrowsMade INTEGER,
    freeThrowsPercentage REAL,
    reboundsDefensive INTEGER,
    reboundsOffensive INTEGER,
    reboundsTotal INTEGER,
    foulsPersonal INTEGER,
    turnovers INTEGER,
    plusMinusPoints REAL,
    trueShootingPct REAL,
    PRIMARY KEY (personId, gameId)
);

CREATE TABLE IF NOT EXISTS season_benchmarks (
    season_year INTEGER PRIMARY KEY,
    season_label TEXT NOT NULL,
    era_name TEXT NOT NULL,
    total_player_games INTEGER NOT NULL,
    avg_points REAL,
    avg_assists REAL,
    avg_rebounds REAL,
    season_ts_pct REAL
);

CREATE TABLE IF NOT EXISTS era_adjusted_stats (
    personId INTEGER NOT NULL,
    gameId INTEGER NOT NULL,
    season_year INTEGER NOT NULL,
    season_label TEXT NOT NULL,
    era_name TEXT NOT NULL,
    firstName TEXT,
    lastName TEXT,
    points_adj REAL,
    assists_adj REAL,
    rebounds_adj REAL,
    ts_pct_diff REAL,
    PRIMARY KEY (personId, gameId),
    FOREIGN KEY (personId, gameId) REFERENCES player_stats (personId, gameId) ON DELETE CASCADE,
    FOREIGN KEY (season_year) REFERENCES season_benchmarks (season_year)
);

CREATE INDEX IF NOT EXISTS idx_player_stats_person_gametype
    ON player_stats (personId, gameType);

CREATE INDEX IF NOT EXISTS idx_player_stats_season_year
    ON player_stats (season_year);

CREATE INDEX IF NOT EXISTS idx_era_adjusted_person_game
    ON era_adjusted_stats (personId, gameId);

CREATE INDEX IF NOT EXISTS idx_era_adjusted_era_name
    ON era_adjusted_stats (era_name);

CREATE INDEX IF NOT EXISTS idx_season_benchmarks_era_season
    ON season_benchmarks (era_name, season_year);
