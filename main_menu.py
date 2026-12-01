import pandas as pd
import streamlit as st
from explain_workload_tab import render_workload_explain_tab
from player_comparison import compare_two_players, get_player_options
from summary_statistics import get_era_summary


def _fmt_float(val, decimals: int = 1, default: str = "N/A") -> str:
    if val is None or pd.isna(val):
        return default
    return f"{float(val):.{decimals}f}"


def _fmt_signed(val, decimals: int = 2, suffix: str = "", default: str = "N/A") -> str:
    if val is None or pd.isna(val):
        return default
    return f"{float(val):+.{decimals}f}{suffix}"


def render_app() -> None:
    st.set_page_config(page_title="NBA Cross-Era Player Comparison", layout="wide")
    st.title("NBA Cross-Era Player Comparison")
    st.caption("Select two players to compare raw career averages and era-adjusted stats.")

    players_df = get_player_options()
    if players_df.empty:
        st.warning(
            "No player records found in `nba_eras.db`. Run `py main.py --init` first."
        )
        return

    name_to_id = dict(zip(players_df["player_name"], players_df["personId"]))
    names = list(name_to_id.keys())

    p1_default = names.index("Michael Jordan") if "Michael Jordan" in names else 0
    default_p2 = (
        "LeBron James"
        if "LeBron James" in names
        else (names[1] if len(names) > 1 else names[0])
    )
    p2_default = names.index(default_p2) if default_p2 in names else (1 if len(names) > 1 else 0)

    col_left, col_right, col_filter = st.columns([2, 2, 1])
    with col_left:
        p1_name = st.selectbox("Player 1", options=names, index=p1_default)
    with col_right:
        p2_name = st.selectbox("Player 2", options=names, index=p2_default)
    with col_filter:
        game_type = st.selectbox(
            "Game Type",
            options=["Regular Season", "Playoffs", "All Games"],
            index=0,
        )

    if p1_name and p2_name:
        comp_df = compare_two_players(
            name_to_id[p1_name], name_to_id[p2_name], game_type=game_type
        )
        st.dataframe(comp_df, use_container_width=True, hide_index=True)

        cols = st.columns(2)
        for col, selected_name in zip(cols, [p1_name, p2_name]):
            pid = name_to_id[selected_name]
            match = comp_df[comp_df["personId"] == pid]
            with col:
                if (
                    match.empty
                    or pd.isna(match.iloc[0]["games_played"])
                    or int(match.iloc[0]["games_played"]) == 0
                ):
                    st.subheader(selected_name)
                    st.info(f"No {game_type} records found for this player.")
                    continue

                row = match.iloc[0]
                pts_diff = (
                    round(float(row["era_adj_ppg"]) - float(row["raw_ppg"]), 1)
                    if pd.notna(row["era_adj_ppg"]) and pd.notna(row["raw_ppg"])
                    else None
                )
                ast_diff = (
                    round(float(row["era_adj_apg"]) - float(row["raw_apg"]), 1)
                    if pd.notna(row["era_adj_apg"]) and pd.notna(row["raw_apg"])
                    else None
                )
                reb_diff = (
                    round(float(row["era_adj_rpg"]) - float(row["raw_rpg"]), 1)
                    if pd.notna(row["era_adj_rpg"]) and pd.notna(row["raw_rpg"])
                    else None
                )

                st.subheader(
                    f"{row['player_name']} ({row['first_season']} to {row['last_season']})"
                )
                st.metric(
                    "Era-Adjusted PPG",
                    _fmt_float(row["era_adj_ppg"], 1),
                    f"{_fmt_signed(pts_diff, 1)} vs Raw ({_fmt_float(row['raw_ppg'], 1)})"
                    if pts_diff is not None
                    else f"Raw: {_fmt_float(row['raw_ppg'], 1)}",
                )
                st.metric(
                    "Era-Adjusted APG",
                    _fmt_float(row["era_adj_apg"], 1),
                    f"{_fmt_signed(ast_diff, 1)} vs Raw ({_fmt_float(row['raw_apg'], 1)})"
                    if ast_diff is not None
                    else f"Raw: {_fmt_float(row['raw_apg'], 1)}",
                )
                st.metric(
                    "Era-Adjusted RPG",
                    _fmt_float(row["era_adj_rpg"], 1),
                    f"{_fmt_signed(reb_diff, 1)} vs Raw ({_fmt_float(row['raw_rpg'], 1)})"
                    if reb_diff is not None
                    else f"Raw: {_fmt_float(row['raw_rpg'], 1)}",
                )
                st.metric(
                    "TS% vs Era Avg",
                    _fmt_signed(row["ts_vs_era_pct"], 2, "%"),
                    f"Raw TS%: {_fmt_float(row['raw_ts_pct'], 1)}%",
                )

    with st.expander("Era Scoring & Efficiency Summary"):
        st.dataframe(get_era_summary(), use_container_width=True, hide_index=True)

    with st.expander("Query Plan & Index Experiment (Before vs. After)"):
        render_workload_explain_tab("nba_eras.db")
