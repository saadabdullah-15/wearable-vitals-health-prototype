# src/wearable_vitals/quality/checks.py

import math
import json
import pandas as pd
from sqlalchemy import text
from ..db import get_engine


def _insert_issues(conn, issues):
    """
    issues: list of dict(user_id, date, rule_name, severity, issue_count, details)
    """
    if not issues:
        return

    payload = []
    for issue in issues:
        payload.append(
            {
                **issue,
                "details": json.dumps(issue.get("details", {})),
            }
        )

    conn.execute(
        text(
            """
            INSERT INTO data_quality_issue (
                user_id, date, rule_name, severity, issue_count, details
            )
            VALUES (
                :user_id, :date, :rule_name, :severity, :issue_count, :details
            )
            """
        ),
        payload,
    )


def check_hr_out_of_range(engine=None, low=30, high=220):
    """
    Heart rate values outside physiologically plausible range.
    """
    if engine is None:
        engine = get_engine()

    with engine.begin() as conn:
        df = pd.read_sql(
            """
            SELECT user_id, ts::date AS date, value
            FROM vital_raw
            WHERE metric_type = 'heart_rate'
            """,
            conn,
        )

    if df.empty:
        return []

    mask = (df["value"] < low) | (df["value"] > high)
    bad = df[mask]

    if bad.empty:
        return []

    grouped = bad.groupby(["user_id", "date"]).size().reset_index(name="cnt")

    issues = []
    for _, row in grouped.iterrows():
        issues.append(
            {
                "user_id": int(row["user_id"]),
                "date": row["date"],
                "rule_name": "hr_out_of_range",
                "severity": "warning",
                "issue_count": int(row["cnt"]),
                "details": {
                    "min_value": float(bad["value"].min()),
                    "max_value": float(bad["value"].max()),
                    "threshold_low": low,
                    "threshold_high": high,
                },
            }
        )
    return issues


def check_negative_steps(engine=None):
    """
    Steps should never be negative.
    """
    if engine is None:
        engine = get_engine()

    with engine.begin() as conn:
        df = pd.read_sql(
            """
            SELECT user_id, ts::date AS date, value
            FROM vital_raw
            WHERE metric_type = 'steps'
            """,
            conn,
        )

    if df.empty:
        return []

    bad = df[df["value"] < 0]
    if bad.empty:
        return []

    grouped = bad.groupby(["user_id", "date"]).size().reset_index(name="cnt")

    issues = []
    for _, row in grouped.iterrows():
        issues.append(
            {
                "user_id": int(row["user_id"]),
                "date": row["date"],
                "rule_name": "negative_steps",
                "severity": "error",
                "issue_count": int(row["cnt"]),
                "details": {},
            }
        )
    return issues


def check_hr_time_gaps(engine=None, gap_minutes=10):
    """
    Detect large time gaps between consecutive heart rate measurements.
    """
    if engine is None:
        engine = get_engine()

    with engine.begin() as conn:
        df = pd.read_sql(
            """
            SELECT user_id, ts, value
            FROM vital_raw
            WHERE metric_type = 'heart_rate'
            ORDER BY user_id, ts
            """,
            conn,
            parse_dates=["ts"],
        )

    if df.empty:
        return []

    df["date"] = df["ts"].dt.date
    issues = []

    for user_id, group in df.groupby("user_id"):
        group = group.sort_values("ts")
        group["diff_min"] = group["ts"].diff().dt.total_seconds() / 60.0

        bad = group[group["diff_min"] > gap_minutes]
        if bad.empty:
            continue

        by_date = bad.groupby("date")["diff_min"].agg(["count", "max"]).reset_index()

        for _, row in by_date.iterrows():
            issues.append(
                {
                    "user_id": int(user_id),
                    "date": row["date"],
                    "rule_name": "hr_time_gap",
                    "severity": "warning",
                    "issue_count": int(row["count"]),
                    "details": {
                        "max_gap_minutes": float(row["max"]),
                        "threshold_minutes": gap_minutes,
                    },
                }
            )

    return issues


def check_sleep_efficiency_bounds(engine=None, low=0.5, high=1.0):
    """
    Sleep efficiency out of expected bounds: TotalMinutesAsleep / TotalTimeInBed
    """
    if engine is None:
        engine = get_engine()

    with engine.begin() as conn:
        df = pd.read_sql(
            """
            SELECT user_id, date, sleep_efficiency
            FROM sleep_daily
            """,
            conn,
        )

    if df.empty:
        return []

    # Handle NaNs safely
    df = df[df["sleep_efficiency"].notna()]
    bad = (df["sleep_efficiency"] < low) | (df["sleep_efficiency"] > high)
    df_bad = df[bad]

    if df_bad.empty:
        return []

    grouped = df_bad.groupby(["user_id", "date"]).size().reset_index(name="cnt")

    issues = []
    for _, row in grouped.iterrows():
        eff_values = df_bad[
            (df_bad["user_id"] == row["user_id"]) & (df_bad["date"] == row["date"])
        ]["sleep_efficiency"]

        issues.append(
            {
                "user_id": int(row["user_id"]),
                "date": row["date"],
                "rule_name": "sleep_efficiency_out_of_bounds",
                "severity": "warning",
                "issue_count": int(row["cnt"]),
                "details": {
                    "min_efficiency": float(eff_values.min()),
                    "max_efficiency": float(eff_values.max()),
                    "threshold_low": low,
                    "threshold_high": high,
                },
            }
        )

    return issues


def check_steps_consistency(engine=None, tolerance_ratio=0.2):
    """
    Compare daily steps from minute-level aggregation vs dailyActivity_merged values.
    Logs an issue if discrepancy > tolerance_ratio (e.g. 0.2 = 20%).
    """
    if engine is None:
        engine = get_engine()

    with engine.begin() as conn:
        # Aggregate minute-level steps
        minute_df = pd.read_sql(
            """
            SELECT user_id, ts::date AS date, SUM(value) AS steps_minute
            FROM vital_raw
            WHERE metric_type = 'steps'
            GROUP BY user_id, ts::date
            """,
            conn,
        )

        # Daily summary steps
        daily_df = pd.read_sql(
            """
            SELECT user_id, date, total_steps
            FROM daily_summary
            """,
            conn,
        )

    if minute_df.empty or daily_df.empty:
        return []

    merged = daily_df.merge(
        minute_df,
        on=["user_id", "date"],
        how="inner",
    )

    if merged.empty:
        return []

    merged["total_steps"] = merged["total_steps"].fillna(0)
    merged["steps_minute"] = merged["steps_minute"].fillna(0)

    # Avoid division by zero
    merged["denom"] = merged["total_steps"].replace(0, pd.NA)
    merged["rel_diff"] = (
        merged["steps_minute"] - merged["total_steps"]
    ).abs() / merged["denom"]
    merged = merged[merged["denom"].notna()]

    # Flag where relative difference > tolerance
    bad = merged[merged["rel_diff"] > tolerance_ratio]

    if bad.empty:
        return []

    issues = []
    for _, row in bad.iterrows():
        issues.append(
            {
                "user_id": int(row["user_id"]),
                "date": row["date"],
                "rule_name": "steps_inconsistent_minute_vs_daily",
                "severity": "warning",
                "issue_count": 1,
                "details": {
                    "total_steps_daily": int(row["total_steps"]),
                    "total_steps_minute": float(row["steps_minute"]),
                    "relative_difference": float(row["rel_diff"]),
                    "tolerance_ratio": tolerance_ratio,
                },
            }
        )

    return issues


def run_all_quality_checks():
    engine = get_engine()
    all_issues = []

    checks = [
        ("HR out of range", check_hr_out_of_range),
        ("Negative steps", check_negative_steps),
        ("HR time gaps", check_hr_time_gaps),
        ("Sleep efficiency", check_sleep_efficiency_bounds),
        ("Steps consistency", check_steps_consistency),
    ]

    for label, fn in checks:
        print(f"Running check: {label}...")
        issues = fn(engine)
        print(f"  Found {len(issues)} issue rows.")
        all_issues.extend(issues)

    if not all_issues:
        print("No quality issues found.")
        return

    # Insert into DB
    with engine.begin() as conn:
        _insert_issues(conn, all_issues)

    print(f"Inserted {len(all_issues)} rows into data_quality_issue.")
