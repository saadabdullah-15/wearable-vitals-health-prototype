import datetime as dt

import pandas as pd
import streamlit as st
from sqlalchemy import create_engine

# Adjust credentials if needed
engine = create_engine(
    "postgresql+psycopg2://wearables_user:wearables_password@localhost:5432/wearables"
)


@st.cache_data
def load_daily_summary():
    df = pd.read_sql("SELECT * FROM daily_summary", engine, parse_dates=["date"])
    df = df.sort_values(["user_id", "date"])
    return df


@st.cache_data
def load_quality_issues():
    try:
        df = pd.read_sql(
            "SELECT * FROM data_quality_issue",
            engine,
            parse_dates=["run_ts", "date"],
        )
        if "date" in df.columns:
            df["date"] = df["date"].dt.normalize()
        return df
    except Exception:
        return pd.DataFrame()


def main():
    st.set_page_config(
        page_title="Wearable Vital Data – Health Monitoring Prototype",
        layout="wide",
    )

    st.title("Wearable Vital Data – Health Monitoring Prototype")
    st.write(
        "Exploring heart rate, steps, and sleep patterns from wearable trackers, "
        "focusing on longitudinal trends and data quality."
    )

    daily = load_daily_summary()
    issues = load_quality_issues()

    if daily.empty:
        st.error("No daily_summary data found. Run the ETL scripts first.")
        return

    # Sidebar filters
    st.sidebar.header("Filters")

    # User selection
    user_ids = sorted(daily["user_id"].unique())
    selected_user = st.sidebar.selectbox("User", user_ids)

    user_data = daily[daily["user_id"] == selected_user].copy()

    # Date range
    min_date = user_data["date"].min()
    max_date = user_data["date"].max()
    default_start = min_date.date()
    default_end = max_date.date()

    date_selection = st.sidebar.date_input(
        "Date range",
        value=(default_start, default_end),
        min_value=min_date.date(),
        max_value=max_date.date(),
    )

    if isinstance(date_selection, tuple):
        start_date, end_date = date_selection
    else:
        start_date = end_date = date_selection

    def _to_timestamp(value):
        if isinstance(value, pd.Timestamp):
            return value
        if isinstance(value, dt.datetime):
            return pd.Timestamp(value)
        if isinstance(value, dt.date):
            return pd.Timestamp(value)
        return None

    start_ts = _to_timestamp(start_date)
    end_ts = _to_timestamp(end_date)

    if start_ts is not None and end_ts is not None:
        mask = (user_data["date"] >= start_ts) & (
            user_data["date"] <= end_ts
        )
        user_data = user_data[mask]

    # Metric selection
    st.sidebar.subheader("Metrics")
    show_hr = st.sidebar.checkbox("Heart rate", True)
    show_steps = st.sidebar.checkbox("Steps", True)
    show_sleep = st.sidebar.checkbox("Sleep", True)

    # Quality issues for selected user/date range
    user_issues = pd.DataFrame()
    if not issues.empty:
        user_issues = issues[issues["user_id"] == selected_user].copy()
        if start_ts is not None and end_ts is not None:
            if "date" in user_issues.columns:
                user_issues = user_issues[
                    (user_issues["date"] >= start_ts)
                    & (user_issues["date"] <= end_ts)
                ]

    # KPIs
    st.subheader("Summary metrics")

    col1, col2, col3 = st.columns(3)

    with col1:
        if show_hr and not user_data["avg_hr"].dropna().empty:
            st.metric(
                "Avg HR (selected period)",
                f"{user_data['avg_hr'].mean():.1f} bpm",
            )
        else:
            st.metric("Avg HR (selected period)", "N/A")

    with col2:
        if show_steps and not user_data["total_steps"].dropna().empty:
            st.metric(
                "Total steps (selected period)",
                f"{int(user_data['total_steps'].sum())}",
            )
        else:
            st.metric("Total steps (selected period)", "N/A")

    with col3:
        if show_sleep and not user_data["total_minutes_asleep"].dropna().empty:
            avg_sleep_hours = (
                user_data["total_minutes_asleep"].mean() / 60.0
            )
            st.metric(
                "Avg sleep duration",
                f"{avg_sleep_hours:.2f} h",
            )
        else:
            st.metric("Avg sleep duration", "N/A")

    # Charts row
    st.subheader(f"Time series – user {selected_user}")

    if user_data.empty:
        st.warning("No data for selected filters.")
        return

    user_data = user_data.set_index("date")

    # Heart rate chart
    if show_hr and not user_data["avg_hr"].dropna().empty:
        st.write("#### Average daily heart rate (bpm)")
        st.line_chart(user_data["avg_hr"])

    # Steps chart
    if show_steps and not user_data["total_steps"].dropna().empty:
        st.write("#### Daily steps")
        st.line_chart(user_data["total_steps"])

    # Sleep chart
    if show_sleep and not user_data["total_minutes_asleep"].dropna().empty:
        st.write("#### Daily sleep duration (minutes)")
        st.line_chart(user_data["total_minutes_asleep"])

    # Quality issues section
    st.subheader("Data quality overview")

    if user_issues.empty:
        st.success("No recorded data quality issues for this user and time range.")
    else:
        st.write(
            "Data quality issues detected. These may indicate missing data, "
            "implausible values, or inconsistencies."
        )

        agg_issues = (
            user_issues.groupby(["rule_name", "severity"])
            .size()
            .reset_index(name="count")
        )
        st.table(agg_issues)

        with st.expander("Show raw issue records"):
            st.dataframe(user_issues)


if __name__ == "__main__":
    main()
