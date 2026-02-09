import streamlit as st
import pandas as pd
import requests
import urllib.parse
import plotly.express as px
import plotly.graph_objects as go

# ================= CONFIGURATION =================
# Security Note: If hosting publicly, use Streamlit Secrets management!
API_TOKEN = "eyJ0eXAiOiJKV1QiLCJhbGciOiJIUzUxMiIsImtpZCI6IjI4YTMxOGY3LTAwMDAtYTFlYi03ZmExLTJjNzQzM2M2Y2NhNSJ9.eyJpc3MiOiJzdXBlcmNlbGwiLCJhdWQiOiJzdXBlcmNlbGw6Z2FtZWFwaSIsImp0aSI6ImRlM2IzNTBjLTY2ZmMtNGI2OS1hNTAyLWZiMDk1N2VlMGE4ZCIsImlhdCI6MTc2NzYzMjE2OSwic3ViIjoiZGV2ZWxvcGVyLzkwYWM0ZWQwLTdmZDQtMDdhMS03NTZmLTMwOWIyNDJjOTIwOSIsInNjb3BlcyI6WyJjbGFzaCJdLCJsaW1pdHMiOlt7InRpZXIiOiJkZXZlbG9wZXIvc2lsdmVyIiwidHlwZSI6InRocm90dGxpbmcifSx7ImNpZHJzIjpbIjEzNy4yMi4xODIuNTAiXSwidHlwZSI6ImNsaWVudCJ9XX0.h3TrwqlwBGYku7BcY8dFNTEn8UKGObfdL3Fc2LxbFkwS3_t_256gDX_4l43iBob01QLPUCBsouWWN2hQuJZqIA" 
CLAN_TAG = "#2GLG28GP0"
# =================================================

# Page Setup (Must be first)
st.set_page_config(
    page_title="CWL Pro Analytics",
    page_icon="⚔️",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom CSS for "Esports" Look
st.markdown("""
    <style>
    .stApp {
        background-color: #0E1117;
    }
    .metric-card {
        background-color: #1A1C24;
        border: 1px solid #333;
        padding: 20px;
        border-radius: 10px;
        text-align: center;
    }
    h1, h2, h3 {
        color: #00FFFF !important;
    }
    div[data-testid="stMetricValue"] {
        color: #FF007F !important;
    }
    </style>
    """, unsafe_allow_html=True)

HEADERS = {"Accept": "application/json", "authorization": f"Bearer {API_TOKEN}"}
BASE_URL = "https://api.clashofclans.com/v1"

@st.cache_data(ttl=300) # Cache data for 5 mins to prevent API spam
def load_data():
    encoded_tag = urllib.parse.quote(CLAN_TAG)
    try:
        group_url = f"{BASE_URL}/clans/{encoded_tag}/currentwar/leaguegroup"
        group_data = requests.get(group_url, headers=HEADERS).json()

        if "rounds" not in group_data:
            return None, None

        players = {}
        daily_stats = []

        def ensure_player(tag, name, th):
            if tag not in players:
                players[tag] = {
                    "Name": name, "Tag": tag, "TH": th,
                    "Attacks": 0, "Stars": 0, "Destruction": 0.0,
                    "Defenses": 0, "StarsLost": 0,
                    "Triples": 0, "Fails": 0
                }
            if th > players[tag]["TH"]: players[tag]["TH"] = th

        for round_idx, round_item in enumerate(group_data["rounds"]):
            if round_item.get("warTags") == ["#0"]: continue

            for war_tag in round_item["warTags"]:
                war_url = f"{BASE_URL}/clanwarleagues/wars/{urllib.parse.quote(war_tag)}"
                war = requests.get(war_url, headers=HEADERS).json()

                if not war or war.get("state") == "notInWar": continue

                if war["clan"]["tag"] == CLAN_TAG:
                    us, them = war["clan"], war["opponent"]
                elif war["opponent"]["tag"] == CLAN_TAG:
                    us, them = war["opponent"], war["clan"]
                else:
                    continue

                # Offense
                stars_today = 0
                for m in us.get("members", []):
                    ensure_player(m["tag"], m["name"], m.get("townhallLevel", 0))
                    if "attacks" in m:
                        for atk in m["attacks"]:
                            players[m["tag"]]["Attacks"] += 1
                            players[m["tag"]]["Stars"] += atk["stars"]
                            players[m["tag"]]["Destruction"] += atk["destructionPercentage"]
                            stars_today += atk["stars"]

                            if atk["stars"] == 3: players[m["tag"]]["Triples"] += 1
                            if atk["stars"] < 2: players[m["tag"]]["Fails"] += 1

                daily_stats.append({"Round": round_idx+1, "Stars": stars_today, "Opponent": them["name"]})

                # Defense
                for m in them.get("members", []):
                    if "attacks" in m:
                        for atk in m["attacks"]:
                            if atk["defenderTag"] in players:
                                players[atk["defenderTag"]]["Defenses"] += 1
                                players[atk["defenderTag"]]["StarsLost"] += atk["stars"]

        # Final Calculations
        data = []
        for tag, p in players.items():
            fair_score = (p["Destruction"] + (p["Stars"]*10)) - (p["StarsLost"]*5)
            avg_dest = (p["Destruction"] / p["Attacks"]) if p["Attacks"] > 0 else 0

            # Badges
            rank = "Soldier"
            if fair_score > 800: rank = "MVP 🏆"
            elif fair_score > 700: rank = "Elite ⚔️"
            elif p["Fails"] > 2: rank = "Feeder 🤡"

            data.append({
                "Name": p["Name"],
                "TH": p["TH"],
                "Fair Score": fair_score,
                "Attacks": p["Attacks"],
                "Stars": p["Stars"],
                "Avg Dest %": avg_dest,
                "Triples": p["Triples"],
                "Net Stars": p["Stars"] - p["StarsLost"],
                "Rank": rank
            })

        return pd.DataFrame(data), pd.DataFrame(daily_stats)

    except Exception as e:
        st.error(f"API Error: {e}")
        return None, None

# ================= APP LAYOUT =================
st.title("⚔️ CWL PRO COMMAND CENTER")
st.caption(f"Live Analytics for {CLAN_TAG}")

df, df_daily = load_data()

if df is not None:
    # --- TOP METRICS ---
    col1, col2, col3, col4 = st.columns(4)
    total_stars = df["Stars"].sum()
    today_stars = df_daily['Stars'].iloc[-1] if not df_daily.empty else 0

    col1.metric("Total Stars", total_stars, delta=f"{today_stars} Today")
    col2.metric("Triple Rate", f"{(df['Triples'].sum() / df['Attacks'].sum()):.1%}")
    col3.metric("Avg Destruction", f"{df['Avg Dest %'].mean():.1f}%")

    mvp = df.loc[df["Fair Score"].idxmax()]
    col4.metric("Current MVP", mvp["Name"], f"{mvp['Fair Score']:.0f} Pts")

    # --- TABS ---
    tab1, tab2, tab3 = st.tabs(["📊 Leaderboard", "📈 Trends", "🤡 Wall of Shame"])

    with tab1:
        st.subheader("Official Standings")

        # Filters
        th_filter = st.multiselect("Filter by Town Hall", sorted(df["TH"].unique(), reverse=True))
        if th_filter:
            show_df = df[df["TH"].isin(th_filter)]
        else:
            show_df = df

        # Dataframe with progress bars
        st.dataframe(
            show_df.sort_values("Fair Score", ascending=False),
            column_config={
                "Avg Dest %": st.column_config.ProgressColumn("Destruction", format="%.1f%%", min_value=0, max_value=100),
                "Fair Score": st.column_config.NumberColumn("Score", format="%.0f"),
                "Net Stars": st.column_config.NumberColumn("Net Stars", format="%+d")
            },
            use_container_width=True,
            hide_index=True
        )

    with tab2:
        col_left, col_right = st.columns(2)

        with col_left:
            st.subheader("Daily Star Performance")
            if not df_daily.empty:
                fig = px.bar(df_daily, x="Round", y="Stars", color="Stars", 
                             color_continuous_scale=["#FF007F", "#00FFFF"],
                             hover_data=["Opponent"])
                fig.update_layout(paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", font_color="white")
                st.plotly_chart(fig, use_container_width=True)

        with col_right:
            st.subheader("Hit Rate by TH Level")
            th_stats = df.groupby("TH")[["Attacks", "Triples"]].sum().reset_index()
            th_stats["Hit Rate"] = th_stats["Triples"] / th_stats["Attacks"]
            fig2 = px.bar(th_stats, x="TH", y="Hit Rate", text_auto=".1%")
            fig2.update_traces(marker_color="#00FFFF")
            fig2.update_layout(paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", font_color="white")
            st.plotly_chart(fig2, use_container_width=True)

    with tab3:
        st.error("⚠️ MISSED ATTACKS & FAILS")
        shame_df = df[df["Rank"] == "Feeder 🤡"][["Name", "TH", "Attacks", "Avg Dest %", "Net Stars"]]
        st.table(shame_df)

else:
    st.warning("No Active CWL Data found. Try again during the season!")
