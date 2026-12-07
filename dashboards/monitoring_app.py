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
st.caption("Read-only operational overview of Bronze ingestion, API quota, and field completeness.")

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
    ORDER BY completeness_pct ASC, field_name ASC
    """
)

today_requests_df = query_df(
    """
    SELECT COALESCE(SUM(requests_used), 0) AS requests_today
    FROM monitoring.v_source_daily_usage
    WHERE day_utc = (NOW() AT TIME ZONE 'UTC')::date
    """
)

# --- Section 1: Top KPI cards ---
st.subheader("1 · Pipeline status now")
col1, col2, col3, col4, col5 = st.columns(5)

unique_jobs = int(overview_df["unique_jobs"].sum()) if not overview_df.empty else 0
total_raw_rows = int(overview_df["total_raw_rows"].sum()) if not overview_df.empty else 0
requests_today = int(today_requests_df["requests_today"].iloc[0])
failed_runs = int(daily_df["failed_runs"].sum()) if not daily_df.empty else 0

valid_durations = runs_df["duration_seconds"].dropna().astype(float)
avg_runtime = f"{valid_durations.mean():.2f} s" if not valid_durations.empty else "—"

col1.metric("Unique listings", f"{unique_jobs:,}")
col2.metric("Total raw versions", f"{total_raw_rows:,}")
col3.metric("API requests today (UTC)", f"{requests_today} / 100")
col4.metric("Failed runs (all time)", f"{failed_runs}")
col5.metric("Avg run duration", avg_runtime)

# --- Section 2: Daily activity & quota ---
st.subheader("2 · Daily ingestion & API usage")
left, right = st.columns(2)

with left:
    st.markdown("**Records inserted vs. skipped per day (UTC)**")
    if not daily_df.empty:
        chart_records = (
            daily_df.groupby("day_utc")[["records_inserted", "records_skipped"]]
            .sum()
            .astype(int)
        )
        st.bar_chart(chart_records)
    else:
        st.info("No runs recorded yet.")

with right:
    st.markdown("**API requests used per day (UTC)**")
    if not daily_df.empty:
        chart_requests = daily_df.groupby("day_utc")[["requests_used"]].sum().astype(int)
        st.bar_chart(chart_requests)
    else:
        st.info("No API usage recorded yet.")

# --- Section 3: Bronze overview & field completeness ---
st.subheader("3 · Bronze sources & field completeness")
left, right = st.columns(2)

with left:
    st.markdown("**Source overview**")
    st.dataframe(overview_df, use_container_width=True, hide_index=True)

with right:
    st.markdown("**Field completeness (%) — latest version per job**")
    if not completeness_df.empty:
        comp_chart = completeness_df[["field_name", "completeness_pct"]].copy()
        comp_chart["completeness_pct"] = comp_chart["completeness_pct"].astype(float)
        st.bar_chart(comp_chart.set_index("field_name"), horizontal=True)
    else:
        st.info("No Bronze records to profile yet.")

with st.expander("View full field completeness table"):
    st.dataframe(completeness_df, use_container_width=True, hide_index=True)

# --- Section 4: Recent runs ---
st.subheader("4 · Recent ingestion runs")
st.dataframe(runs_df, use_container_width=True, hide_index=True)