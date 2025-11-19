import pandas as pd
from sqlalchemy import create_engine, text
from ..db import get_engine
from ..utils.io import load_raw_csv
import io


def load_heart_rate_copy_stdin():
    # Load CSV and parse dates
    df = load_raw_csv("heartrate_seconds_merged.csv", parse_dates=["Time"])

    # Rename columns to match DB schema
    df = df.rename(columns={"Id": "external_id", "Time": "ts", "Value": "hr"})

    # Get database engine
    engine = get_engine()

    with engine.begin() as conn:
        # Map external_id -> user_id
        users = conn.execute(
            text("SELECT id, external_id FROM user_account")
        ).fetchall()
        id_map = {row.external_id: row.id for row in users}

        # Keep only rows with known users
        df = df[df["external_id"].isin(id_map.keys())]

        # Map external_id to user_id
        df["user_id"] = df["external_id"].map(id_map).astype(int)

        # Prepare final DataFrame
        df_to_insert = pd.DataFrame(
            {
                "user_id": df["user_id"],
                "ts": df["ts"],
                "metric_type": "heart_rate",
                "value": df["hr"].astype(float),
                "unit": "bpm",
                "source": "heartrate_seconds",
            }
        )

        # Convert DataFrame to CSV in memory
        csv_buffer = io.StringIO()
        df_to_insert.to_csv(csv_buffer, index=False, header=False)
        csv_buffer.seek(0)

        # Use psycopg2 connection for COPY FROM STDIN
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
        f"Inserted {len(df_to_insert)} heart rate rows into vital_raw using COPY FROM STDIN."
    )


if __name__ == "__main__":
    load_heart_rate_copy_stdin()
