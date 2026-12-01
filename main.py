import sys
from database_initialization import initialize_database
from era_adjustment import rebuild_era_adjusted_stats
from main_menu import render_app


def run_setup() -> None:
    loaded = initialize_database()
    seasons_cnt, adj_cnt = rebuild_era_adjusted_stats()
    print(
        f"Initialized {loaded:,} player-game records, "
        f"{seasons_cnt} season benchmarks, and {adj_cnt:,} era-adjusted rows."
    )


if "--init" in sys.argv:
    run_setup()
else:
    render_app()
