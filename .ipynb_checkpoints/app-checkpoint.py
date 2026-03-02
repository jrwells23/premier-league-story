import altair as alt
import numpy as np
import pandas as pd
import streamlit as st
from pathlib import Path

st.set_page_config(
    page_title="Premier League: What changed from 2023–24 to 2024–25?",
    layout="wide",
)

DATA_DIR = Path(__file__).parent / "data"

@st.cache_data
def load_data():
    team_season = pd.read_csv(DATA_DIR / "team_season.csv")
    df_2 = pd.read_csv(DATA_DIR / "match_team_long.csv")
    home_away_wide = pd.read_csv(DATA_DIR / "home_away_wide.csv")

    team_season["season"] = team_season["season"].astype(str)
    df_2["season"] = df_2["season"].astype(str)
    home_away_wide["season"] = home_away_wide["season"].astype(str)

    if "Date" in df_2.columns:
        df_2["Date"] = pd.to_datetime(df_2["Date"], errors="coerce")

    return team_season, df_2, home_away_wide

team_season, df_2, home_away_wide = load_data()

st.title("What drove changes in results from the 2023–24 Premier League to 2024–25?")
st.caption("An explorable, chart-driven story using match results from the last two seasons of England’s Premier League.")

with st.sidebar:
    st.header("How to interact")
    st.markdown(
        "- **Click** teams in charts to highlight them (multi-select is on).\n"
        "- Use the **Season** toggle and **metric** dropdowns embedded in charts.\n"
        "- In the home-vs-away view, **brush** a rectangle to select teams for the ranked list."
    )
    st.divider()
    st.caption("Data tables used here are derived from the HW3 notebook output.")

def season_table(season: str) -> pd.DataFrame:
    d = team_season[team_season["season"] == season].sort_values("position").copy()
    d["points"] = d["points"].astype(int)
    d["goal_diff"] = d["goal_diff"].astype(int)
    return d[["position", "team", "points", "goal_diff", "goals", "opponent_goals"]]

s2324 = season_table("2023–24")
s2425 = season_table("2024–25")

col_a, col_b, col_c, col_d = st.columns(4)

top_2324 = int(s2324["points"].max())
top_2425 = int(s2425["points"].max())
bot_2324 = int(s2324["points"].min())
bot_2425 = int(s2425["points"].min())

champion_2324_team = s2324.iloc[0]['team']
champion_2425_team = s2425.iloc[0]['team']

col_a.metric("2023–24 champion", champion_2324_team)
col_b.metric("2024–25 champion", champion_2425_team)

col_c.metric(
    "Top points",
    f"{top_2324} -> {top_2425}",
    delta=top_2425 - top_2324,
    delta_color="normal",
)

col_d.metric(
    "Bottom points",
    f"{bot_2324} -> {bot_2425}",
    delta=bot_2425 - bot_2324,
    delta_color="normal",
)

st.markdown(
    """
In back‑to‑back seasons, league outcomes can change dramatically. A champion may slip, a team may rise rapidly, and others are relegated to lower leagues. This data story uses three interactive views to trace those swings:

1) **Season outcomes** (points and goal difference)  
2) **Attacking consistency** across matchweeks  
3) **Home vs away** performance as a hidden feature
"""
)

st.divider()

# charts from HW3
team_select = alt.selection_point(fields=["team"], on="click", toggle=True, empty=True)

season_view = alt.param(
    name="Season",
    value="Both",
    bind=alt.binding_radio(
        options=["Both", "2023–24", "2024–25"],
        name="Season: ",
    ),
)

metric_q2 = alt.param(
    name="MetricQ2",
    value="mean_shots_on_target",
    bind=alt.binding_select(
        options=["mean_goals", "mean_shots_on_target", "mean_corners", "mean_fouls"],
        name="Rolling metric: ",
    ),
)

metric_param = alt.param(
    name="PerfMetric",
    value="points",
    bind=alt.binding_select(
        options=["points", "goal_diff", "shots_on_target", "goals"],
        name="Metric: ",
    ),
)

team_brush = alt.selection_interval(encodings=["x", "y"], empty=False)

# Q1
q1_base = alt.Chart(team_season).encode(
    x=alt.X("season:N", title="Season", sort=["2023–24", "2024–25"]),
    y=alt.Y("points:Q", title="Points"),
    color=alt.Color("team:N", legend=None),
    opacity=alt.condition(team_select, alt.value(1.0), alt.value(0.15)),
    tooltip=["team:N", "season:N", "points:Q", "shots_on_target:Q"],
)
q1_lines = q1_base.mark_line()
q1_points = q1_base.mark_circle(size=80).add_params(team_select)

q1_left = (q1_lines + q1_points).properties(
    width=350, height=320, title="Points by season (click teams to compare)"
)

q1_right = (
    alt.Chart(team_season)
    .add_params(season_view)
    .transform_filter(team_select)
    .transform_filter("(Season == 'Both') || (datum.season == Season)")
    .transform_fold(["points", "goal_diff", "shots_on_target"], as_=["metric", "value"])
    .mark_bar()
    .encode(
        x=alt.X("season:N", title="Season", sort=["2023–24", "2024–25"]),
        y=alt.Y("value:Q", title=None),
        column=alt.Column("metric:N", title=None),
        tooltip=["team:N", "season:N", "metric:N", alt.Tooltip("value:Q", title="Value")],
    )
    .properties(width=230, height=220, title="Selected teams: points / goal diff / SOT")
)

q1_chart = q1_left | q1_right

# Q2
q2_base = (
    alt.Chart(df_2)
    .add_params(metric_q2, season_view, team_select)
    .transform_filter("(Season == 'Both') || (datum.season == Season)")
    .transform_calculate(
        value=(
            "MetricQ2 == 'mean_goals' ? datum.mean_goals : "
            "MetricQ2 == 'mean_corners' ? datum.mean_corners : "
            "MetricQ2 == 'mean_fouls' ? datum.mean_fouls : "
            "datum.mean_shots_on_target"
        )
    )
)

q2_lines = q2_base.mark_line().encode(
    x=alt.X("matchweek:Q", title="Matchweek"),
    y=alt.Y("value:Q", title="Rolling average"),
    color=alt.Color("season:N", title="Season"),
    detail="team:N",
    opacity=alt.condition(team_select, alt.value(1.0), alt.value(0.10)),
    tooltip=["team:N", "season:N", alt.Tooltip("matchweek:Q", title="Matchweek"), alt.Tooltip("value:Q", title="Rolling avg", format=".2f")],
)

q2_points = q2_base.mark_circle(size=50).encode(
    x="matchweek:Q",
    y="value:Q",
    color=alt.Color("season:N", title="Season"),
    opacity=alt.condition(team_select, alt.value(1.0), alt.value(0.10)),
)

q2_chart = (q2_lines + q2_points).properties(
    width=700, height=320, title="Attacking consistency (3-match rolling averages)"
)

# Q3
q3_base = (
    alt.Chart(home_away_wide)
    .add_params(season_view, team_brush, metric_param, team_select)
    .transform_filter("(Season == 'Both') || (datum.season == Season)")
    .transform_filter(team_select)
    .transform_calculate(
        xval=(
            "PerfMetric == 'points' ? datum.points_home : "
            "PerfMetric == 'goal_diff' ? datum.goal_diff_home : "
            "PerfMetric == 'shots_on_target' ? datum.shots_on_target_home : "
            "datum.goals_home"
        ),
        yval=(
            "PerfMetric == 'points' ? datum.points_away : "
            "PerfMetric == 'goal_diff' ? datum.goal_diff_away : "
            "PerfMetric == 'shots_on_target' ? datum.shots_on_target_away : "
            "datum.goals_away"
        ),
    )
)

scatter = (
    q3_base.mark_circle(size=120)
    .encode(
        x=alt.X("xval:Q", title="Home"),
        y=alt.Y("yval:Q", title="Away"),
        color=alt.Color("season:N", title="Season"),
        opacity=alt.condition(team_select, alt.value(1.0), alt.value(0.15)),
        tooltip=["team:N", "season:N", alt.Tooltip("xval:Q", title="Home value"), alt.Tooltip("yval:Q", title="Away value")],
    )
    .properties(width=350, height=320, title="Home vs away performance (toggle metric)")
)

diag = (
    q3_base
    .mark_line(opacity=0.35)
    .transform_aggregate(xmin="min(xval)", xmax="max(xval)", ymin="min(yval)", ymax="max(yval)")
    .transform_calculate(lo="min(datum.xmin, datum.ymin)", hi="max(datum.xmax, datum.ymax)")
    .transform_fold(["lo", "hi"], as_=["which", "t"])
    .transform_calculate(x="datum.t", y="datum.t")
    .mark_line()
    .encode(x="x:Q", y="y:Q")
)

brushed_list = (
    q3_base.transform_filter(team_brush)
    .mark_bar()
    .encode(
        y=alt.Y("team:N", sort="-x", title=None, axis=alt.Axis(labelLimit=0)),
        x=alt.X("xval:Q", title="Home value (selected metric)", axis=alt.Axis(labelLimit=0)),
        color=alt.Color("season:N", legend=None),
        tooltip=["team:N", "season:N", alt.Tooltip("xval:Q", title="Home"), alt.Tooltip("yval:Q", title="Away")],
    )
    .properties(width=350, height=320, title="Brushed teams (ranked by home value)")
)

q3_chart = (scatter + diag) | brushed_list

# section 1

st.subheader("1) Season outcomes: the table moved (a lot)")
st.markdown(
    """
Start with the simplest summary: **points by season**.  
Click a team (or several) and watch how their points and goal difference change.

A few standout swings between seasons:
- **Tottenham**: 66 -> 38 points  
- **Nott’m Forest**: 36 -> 65 points  
- **Manchester City**: 91 -> 71 points  
- **Liverpool**: 82 -> 84 points (and the title)
"""
)

st.altair_chart(q1_chart, use_container_width=True)

st.markdown("**Biggest point swings (teams present in both seasons):**")
common = (
    team_season.pivot(index="team", columns="season", values="points")
    .dropna()
    .assign(delta_points=lambda d: d["2024–25"] - d["2023–24"])
    .sort_values("delta_points", ascending=False)
    .reset_index()
)
st.dataframe(common[["team", "2023–24", "2024–25", "delta_points"]], use_container_width=True, hide_index=True)

st.divider()

#section 2
st.subheader("2) Consistency: streaks, slumps and consistency")
st.markdown(
    """
Match-to-match performance is what determines those league rankings above.

This view tracks a **3‑match rolling average** for a selected attacking or disciplinary metric.
Use it to spot:
- teams that stay near a “steady baseline”
- teams that bounce between hot and cold stretches

Try switching between **mean_shots_on_target** and **mean_goals** and compare seasons.
"""
)

st.altair_chart(q2_chart, use_container_width=True)

st.divider()

# section 3
st.subheader("3) Home vs away: is there an advantage?")
st.markdown(
    """
Home advantage is real according to the data, but it isn’t evenly distributed across teams.

In the scatterplot, the diagonal line is **home = away**.  
- Points **above** the line: stronger away performance  
- Points **below** the line: home-heavy profile  

Brush a rectangle to populate the ranked list on the right, then toggle the metric.
"""
)

st.altair_chart(q3_chart, use_container_width=True)

st.divider()

# dashboard
st.subheader("Explore: the full linked dashboard (HW3 layout)")
st.markdown(
    "If you want to explore in a coordinated view (linked selections across all charts), use the dashboard below."
)

dashboard = alt.vconcat(q1_chart,q2_chart, q3_chart).properties(title="Premier League Team Analysis Dashboard")

st.altair_chart(dashboard, use_container_width=False)

with st.expander("Methodology and Limitation notes"):
    st.markdown(
        """
**Methodology:**
- Match data is transformed into a team-level table (home + away rows), then aggregated by team/season for the summary views.
- Rolling metrics use a 3-match window (min_periods=1).

**Limitations:**
- The analysis compares only 2023–24 and 2024–25, so patterns may reflect short-term noise rather than stable team performance.
- Team averages and home/away performance don’t control for opponent quality or fixture difficulty.
"""
    )
