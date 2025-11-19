# src/wearable_vitals/etl/sleep.py
import pandas as pd
from sqlalchemy import text
from ..db import get_engine
from ..utils.io import load_raw_csv


def load_sleep_daily():
    df = load_raw_csv("sleepDay_merged.csv")
    df = df.rename(columns={"Id": "external_id", "SleepDay": "sleep_day"})

    # Example format: "4/12/2016 12:00:00 AM"
    df["sleep_day"] = pd.to_datetime(
        df["sleep_day"], format="%m/%d/%Y %I:%M:%S %p", errors="coerce"
    )
    df["date"] = df["sleep_day"].dt.date

    # Compute sleep efficiency
    df["sleep_efficiency"] = df["TotalMinutesAsleep"] / df["TotalTimeInBed"]
    df["sleep_efficiency"] = df["sleep_efficiency"].replace([float("inf")], None)

    engine = get_engine()
    with engine.begin() as conn:
        users = conn.execute(
            text("SELECT id, external_id FROM user_account")
        ).fetchall()
        id_map = {row.external_id: row.id for row in users}

        sleep_rows = []
        summary_rows = []

        for _, row in df.iterrows():
            ext_id = int(row["external_id"])
            if ext_id not in id_map:
                continue

            user_id = id_map[ext_id]
            date = row["date"]

            total_sleep_records = int(row.get("TotalSleepRecords", 0) or 0)
            minutes_asleep = int(row.get("TotalMinutesAsleep", 0) or 0)
            time_in_bed = int(row.get("TotalTimeInBed", 0) or 0)
            efficiency = float(row.get("sleep_efficiency") or 0.0)

            sleep_rows.append(
                {
                    "user_id": user_id,
                    "date": date,
                    "total_sleep_records": total_sleep_records,
                    "total_minutes_asleep": minutes_asleep,
                    "total_time_in_bed": time_in_bed,
                    "sleep_efficiency": efficiency,
                    "source": "sleepDay_merged",
                }
            )

            summary_rows.append(
                {
                    "user_id": user_id,
                    "date": date,
                    "total_minutes_asleep": minutes_asleep,
                    "total_time_in_bed": time_in_bed,
                    "sleep_efficiency": efficiency,
                }
            )

        # Upsert into sleep_daily
        for row in sleep_rows:
            conn.execute(
                text(
                    """
                    INSERT INTO sleep_daily (
                        user_id, date, total_sleep_records,
                        total_minutes_asleep, total_time_in_bed,
                        sleep_efficiency, source
                    )
                    VALUES (
                        :user_id, :date, :total_sleep_records,
                        :total_minutes_asleep, :total_time_in_bed,
                        :sleep_efficiency, :source
                    )
                    ON CONFLICT (user_id, date) DO UPDATE SET
                        total_sleep_records = EXCLUDED.total_sleep_records,
                        total_minutes_asleep = EXCLUDED.total_minutes_asleep,
                        total_time_in_bed = EXCLUDED.total_time_in_bed,
                        sleep_efficiency = EXCLUDED.sleep_efficiency,
                        source = EXCLUDED.source;
                    """
                ),
                row,
            )

        # Upsert into daily_summary
        for row in summary_rows:
            conn.execute(
                text(
                    """
                    INSERT INTO daily_summary (
                        user_id, date,
                        total_minutes_asleep, total_time_in_bed, sleep_efficiency
                    )
                    VALUES (
                        :user_id, :date,
                        :total_minutes_asleep, :total_time_in_bed, :sleep_efficiency
                    )
                    ON CONFLICT (user_id, date) DO UPDATE SET
                        total_minutes_asleep = EXCLUDED.total_minutes_asleep,
                        total_time_in_bed = EXCLUDED.total_time_in_bed,
                        sleep_efficiency = EXCLUDED.sleep_efficiency;
                    """
                ),
                row,
            )

    print(f"Upserted {len(sleep_rows)} rows into sleep_daily and daily_summary.")


if __name__ == "__main__":
    load_sleep_daily()
