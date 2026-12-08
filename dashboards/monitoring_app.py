import os

import pandas as pd
import psycopg
import streamlit as st
from dotenv import load_dotenv

load_dotenv()

st.set_page_config(
    page_title="Wayfinder — Pipeline Monitoring",
    layout="wide",
)


def get_connection():
    return psycopg.connect(
        host=os.environ["POSTGRES_HOST"],
        port=os.environ["POSTGRES_PORT"],
        dbname=os.environ["POSTGRES_DB"],
        user=os.environ["POSTGRES_USER"],
        password=os.environ["POSTGRES_PASSWORD"],
        connect_timeout=10,
    )


def query_df(sql: str) -> pd.DataFrame:
    with get_connection() as conn:
        with conn.cursor() as cursor:
            cursor.execute(sql)
            columns = [desc.name for desc in cursor.description]
            rows = cursor.fetchall()
    return pd.DataFrame(rows, columns=columns)


st.title("Wayfinder — Pipeline Monitoring")
st.caption("Read-only operational overview of Bronze ingestion, Silver sync, API quota, and field completeness.")

if st.button("Refresh data"):
    st.rerun()

overview_df = query_df(
    """
    SELECT source, total_raw_rows, unique_jobs, unique_versions,
           first_ingested_at, last_ingested_at
    FROM monitoring.v_bronze_source_overview
    ORDER BY source
    """
)

silver_df = query_df(
    """
    SELECT source,
           COALESCE(country_code, 'N/A') AS country_code,
           work_mode,
           COUNT(*) AS jobs_count
    FROM silver.jobs
    GROUP BY source, COALESCE(country_code, 'N/A'), work_mode
    ORDER BY source, jobs_count DESC
    """
)

daily_df = query_df(
    """
    SELECT source, day_utc, total_runs, succeeded_runs, failed_runs,
           requests_used, records_retrieved, records_inserted,
           records_skipped, avg_duration_seconds
    FROM monitoring.v_source_daily_usage
    ORDER BY day_utc ASC
    """
)

runs_df = query_df(
    """
    SELECT run_id, source, status, started_at, finished_at,
           duration_seconds, requests_made, records_retrieved,
           records_inserted, records_skipped, skip_rate_pct, error_message
    FROM monitoring.v_ingestion_run_stats
    ORDER BY started_at DESC
    LIMIT 50
    """
)

completeness_df = query_df(
    """
    SELECT source, field_name, populated_jobs, total_unique_jobs, completeness_pct
    FROM monitoring.v_bronze_field_completeness
    ORDER BY source ASC, completeness_pct ASC, field_name ASC
    """
)

today_usage_df = query_df(
    """
    SELECT source, COALESCE(SUM(requests_used), 0) AS requests_today
    FROM monitoring.v_source_daily_usage
    WHERE day_utc = (NOW() AT TIME ZONE 'UTC')::date
    GROUP BY source
    ORDER BY source
    """
)

# --- Section 1: Top KPI cards ---
st.subheader("1 · Pipeline status now")
col1, col2, col3, col4, col5 = st.columns(5)

unique_bronze = int(overview_df["unique_jobs"].sum()) if not overview_df.empty else 0
total_silver = int(silver_df["jobs_count"].sum()) if not silver_df.empty else 0
requests_today_total = (
    int(today_usage_df["requests_today"].sum()) if not today_usage_df.empty else 0
)
failed_runs = int(daily_df["failed_runs"].sum()) if not daily_df.empty else 0

valid_durations = runs_df["duration_seconds"].dropna().astype(float)
avg_runtime = f"{valid_durations.mean():.2f} s" if not valid_durations.empty else "—"

col1.metric("Unique Bronze jobs", f"{unique_bronze:,}")
col2.metric("Silver jobs", f"{total_silver:,}")
col3.metric("API calls today (UTC)", f"{requests_today_total:,}")
col4.metric("Failed runs (all time)", f"{failed_runs}")
col5.metric("Avg run duration", avg_runtime)

DAILY_LIMITS = {"radar_emprego": 100}
if not today_usage_df.empty:
    parts = [
        f"{row['source']}: {int(row['requests_today'])} / {DAILY_LIMITS[row['source']]}"
        if row["source"] in DAILY_LIMITS
        else f"{row['source']}: {int(row['requests_today'])}"
        for _, row in today_usage_df.iterrows()
    ]
    st.caption("Today (UTC) by source — " + "  |  ".join(parts))

# --- Section 2: Daily activity & quota ---
st.subheader("2 · Daily ingestion & API usage")
left, right = st.columns(2)

if not daily_df.empty:
    daily_plot = daily_df.copy()
    daily_plot["day_label"] = daily_plot["day_utc"].astype(str)

with left:
    st.markdown("**Records inserted vs. skipped per day (UTC)**")
    if not daily_df.empty:
        chart_records = (
            daily_plot.groupby("day_label")[["records_inserted", "records_skipped"]]
            .sum()
            .astype(int)
            .rename(columns={"records_inserted": "Inserted", "records_skipped": "Skipped"})
        )
        st.bar_chart(chart_records)
    else:
        st.info("No runs recorded yet.")

with right:
    st.markdown("**API requests used per day (UTC)**")
    if not daily_df.empty:
        chart_requests = (
            daily_plot.pivot_table(
                index="day_label",
                columns="source",
                values="requests_used",
                aggfunc="sum",
                fill_value=0,
            )
            .astype(int)
        )
        st.bar_chart(chart_requests)
    else:
        st.info("No API usage recorded yet.")

# --- Section 3: Bronze & Silver overview ---
st.subheader("3 · Bronze & Silver overview")
left, right = st.columns(2)

with left:
    st.markdown("**Bronze source overview**")
    st.dataframe(overview_df, use_container_width=True, hide_index=True)

with right:
    st.markdown("**Silver jobs by source, country & work mode**")
    if not silver_df.empty:
        silver_sources = ["All sources"] + sorted(silver_df["source"].unique().tolist())
        selected_silver_source = st.selectbox(
            "Filter Silver by source",
            silver_sources,
            key="silver_source_filter",
        )
        if selected_silver_source == "All sources":
            silver_display = (
                silver_df.groupby(["country_code", "work_mode"], as_index=False)["jobs_count"]
                .sum()
                .sort_values("jobs_count", ascending=False)
            )
        else:
            silver_display = silver_df[silver_df["source"] == selected_silver_source][
                ["country_code", "work_mode", "jobs_count"]
            ]
        st.dataframe(silver_display, use_container_width=True, hide_index=True)
    else:
        st.info("No Silver jobs synced yet.")

# --- Section 4: Field completeness (per source) ---
st.subheader("4 · Bronze field completeness (%)")
if not completeness_df.empty:
    sources = sorted(completeness_df["source"].unique().tolist())
    selected_source = st.selectbox("Select source", sources)
    filtered = completeness_df[completeness_df["source"] == selected_source].copy()
    filtered["completeness_pct"] = filtered["completeness_pct"].astype(float)

    st.bar_chart(
        filtered[["field_name", "completeness_pct"]].set_index("field_name"),
        horizontal=True,
    )
    with st.expander(f"View full completeness table ({selected_source})"):
        st.dataframe(filtered, use_container_width=True, hide_index=True)
else:
    st.info("No Bronze records to profile yet.")

# --- Section 5: Recent runs ---
st.subheader("5 · Recent ingestion runs")
st.dataframe(runs_df, use_container_width=True, hide_index=True)