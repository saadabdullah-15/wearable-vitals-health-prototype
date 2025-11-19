# src/wearable_vitals/etl/hr_aggregates.py
import pandas as pd
from sqlalchemy import text
from ..db import get_engine


def build_daily_hr_aggregates():
    engine = get_engine()
    with engine.begin() as conn:
        # Load heart rate data
        df = pd.read_sql(
            """
            SELECT user_id, ts, value
            FROM vital_raw
            WHERE metric_type = 'heart_rate'
            """,
            conn,
            parse_dates=["ts"],
        )

    if df.empty:
        print("No heart rate data found.")
        return

    df["date"] = df["ts"].dt.date

    daily = (
        df.groupby(["user_id", "date"])["value"]
        .agg(avg_hr="mean", max_hr="max", min_hr="min")
        .reset_index()
    )

    with engine.begin() as conn:
        for _, row in daily.iterrows():
            conn.execute(
                text(
                    """
                    INSERT INTO daily_summary (
                        user_id, date, avg_hr, max_hr, min_hr
                    )
                    VALUES (:user_id, :date, :avg_hr, :max_hr, :min_hr)
                    ON CONFLICT (user_id, date) DO UPDATE SET
                        avg_hr = EXCLUDED.avg_hr,
                        max_hr = EXCLUDED.max_hr,
                        min_hr = EXCLUDED.min_hr;
                    """
                ),
                {
                    "user_id": int(row["user_id"]),
                    "date": row["date"],
                    "avg_hr": float(row["avg_hr"]),
                    "max_hr": float(row["max_hr"]),
                    "min_hr": float(row["min_hr"]),
                },
            )

    print(f"Upserted {len(daily)} daily HR aggregate rows into daily_summary.")


if __name__ == "__main__":
    build_daily_hr_aggregates()
