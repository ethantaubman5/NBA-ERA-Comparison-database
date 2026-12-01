import sqlite3

DB_PATH = "nba_eras.db"
TABLE = "player_stats"

conn = sqlite3.connect(DB_PATH)
cur = conn.cursor()

# Inspect actual columns in player_stats
cols = [row[1] for row in cur.execute(f"PRAGMA table_info({TABLE});").fetchall()]
print("Columns in player_stats:", cols)

# Pick a likely season/year column if present, otherwise first column
candidate_cols = [
    c for c in cols
    if any(k in c.lower() for k in ["season", "year", "player", "person", "game"])
]
target_col = candidate_cols[0] if candidate_cols else cols[0]

sample_val_row = cur.execute(
    f"SELECT {target_col} FROM {TABLE} WHERE {target_col} IS NOT NULL LIMIT 1;"
).fetchone()
sample_val = sample_val_row[0] if sample_val_row else 2023

if isinstance(sample_val, str):
    where_clause = f"{target_col} = '{sample_val.replace(chr(39), chr(39)*2)}'"
else:
    where_clause = f"{target_col} = {sample_val}"

query = f"SELECT * FROM {TABLE} WHERE {where_clause} LIMIT 25"
index_name = f"idx_demo_{target_col}"

# Ensure clean start
cur.execute(f"DROP INDEX IF EXISTS {index_name};")
conn.commit()

print(f"\nQuery: {query}\n")

print("=== BEFORE INDEX ===")
for row in cur.execute(f"EXPLAIN QUERY PLAN {query};"):
    print(row)

cur.execute(f"CREATE INDEX {index_name} ON {TABLE}({target_col});")
conn.commit()

print("\n=== AFTER INDEX ===")
for row in cur.execute(f"EXPLAIN QUERY PLAN {query};"):
    print(row)

# Clean up temporary demo index
cur.execute(f"DROP INDEX IF EXISTS {index_name};")
conn.commit()
conn.close()
print("\nDone (temporary demo index cleaned up).")
