# src/wearable_vitals/etl/activity.py
import pandas as pd
from sqlalchemy import text
from ..db import get_engine
from ..utils.io import load_raw_csv


def load_daily_activity():
    df = load_raw_csv("dailyActivity_merged.csv")
    df = df.rename(columns={"Id": "external_id", "ActivityDate": "date"})

    # Ensure date is parsed as date (not datetime)
    df["date"] = pd.to_datetime(df["date"]).dt.date

    engine = get_engine()
    with engine.begin() as conn:
        users = conn.execute(
            text("SELECT id, external_id FROM user_account")
        ).fetchall()
        id_map = {row.external_id: row.id for row in users}

        rows = []
        for _, row in df.iterrows():
            ext_id = int(row["external_id"])
            if ext_id not in id_map:
                continue

            # Assume distance is in miles, convert to km
            total_distance_km = float(row.get("TotalDistance", 0.0)) * 1.609

            rows.append(
                {
                    "user_id": id_map[ext_id],
                    "date": row["date"],
                    "total_steps": int(row.get("TotalSteps", 0) or 0),
                    "total_distance_km": total_distance_km,
                    "very_active_minutes": int(row.get("VeryActiveMinutes", 0) or 0),
                    "fairly_active_minutes": int(
                        row.get("FairlyActiveMinutes", 0) or 0
                    ),
                    "lightly_active_minutes": int(
                        row.get("LightlyActiveMinutes", 0) or 0
                    ),
                    "sedentary_minutes": int(row.get("SedentaryMinutes", 0) or 0),
                    "calories": int(row.get("Calories", 0) or 0),
                }
            )

        # Upsert into daily_summary
        for row in rows:
            conn.execute(
                text(
                    """
                    INSERT INTO daily_summary (
                        user_id, date, total_steps, total_distance_km,
                        very_active_minutes, fairly_active_minutes,
                        lightly_active_minutes, sedentary_minutes, calories
                    )
                    VALUES (
                        :user_id, :date, :total_steps, :total_distance_km,
                        :very_active_minutes, :fairly_active_minutes,
                        :lightly_active_minutes, :sedentary_minutes, :calories
                    )
                    ON CONFLICT (user_id, date) DO UPDATE SET
                        total_steps = EXCLUDED.total_steps,
                        total_distance_km = EXCLUDED.total_distance_km,
                        very_active_minutes = EXCLUDED.very_active_minutes,
                        fairly_active_minutes = EXCLUDED.fairly_active_minutes,
                        lightly_active_minutes = EXCLUDED.lightly_active_minutes,
                        sedentary_minutes = EXCLUDED.sedentary_minutes,
                        calories = EXCLUDED.calories;
                    """
                ),
                row,
            )

    print(f"Upserted {len(rows)} daily activity rows into daily_summary.")


if __name__ == "__main__":
    load_daily_activity()
