# src/wearable_vitals/etl/steps.py
import pandas as pd
from sqlalchemy import text
from ..db import get_engine
from ..utils.io import load_raw_csv
import io


def load_minute_steps_copy():
    # Load CSV with correct 12-hour timestamp format
    df = load_raw_csv(
        "minuteStepsNarrow_merged.csv",
        parse_dates=["ActivityMinute"],
        date_format="%m/%d/%Y %I:%M:%S %p",
    )

    # Rename columns to match DB schema
    df = df.rename(
        columns={"Id": "external_id", "ActivityMinute": "ts", "Steps": "steps"}
    )

    engine = get_engine()

    with engine.begin() as conn:
        # Map external_id -> user_id
        users = conn.execute(
            text("SELECT id, external_id FROM user_account")
        ).fetchall()
        id_map = {row.external_id: row.id for row in users}

        # Keep only known users
        df = df[df["external_id"].isin(id_map.keys())]

        # Map external_id to user_id
        df["user_id"] = df["external_id"].map(id_map).astype(int)

        # Prepare final DataFrame for insertion
        df_to_insert = pd.DataFrame(
            {
                "user_id": df["user_id"],
                "ts": df["ts"],
                "metric_type": "steps",
                "value": df["steps"].astype(float),
                "unit": "count",
                "source": "minute_steps",
            }
        )

        # Convert DataFrame to in-memory CSV
        csv_buffer = io.StringIO()
        df_to_insert.to_csv(csv_buffer, index=False, header=False)
        csv_buffer.seek(0)

        # Use psycopg2 COPY FROM STDIN for fast insertion
        raw_conn = conn.connection
        cur = raw_conn.cursor()
        cur.copy_from(
            file=csv_buffer,
            table="vital_raw",
            sep=",",
            columns=("user_id", "ts", "metric_type", "value", "unit", "source"),
        )
        cur.close()

    print(
        f"Inserted {len(df_to_insert)} minute-step rows into vital_raw using COPY FROM STDIN."
    )


if __name__ == "__main__":
    load_minute_steps_copy()
