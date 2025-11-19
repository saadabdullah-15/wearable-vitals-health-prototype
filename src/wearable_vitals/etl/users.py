import pandas as pd
from sqlalchemy import text
from ..db import get_engine
from ..utils.io import load_raw_csv

def load_users_from_files() -> None:
    # We'll use Id from any file; let's just pick dailyActivity_merged
    df = load_raw_csv("dailyActivity_merged.csv")
    unique_ids = pd.Series(df["Id"].unique())

    engine = get_engine()
    with engine.begin() as conn:
        for ext_id in unique_ids:
            conn.execute(
                text("""
                    INSERT INTO user_account (external_id)
                    VALUES (:ext_id)
                    ON CONFLICT (external_id) DO NOTHING
                """),
                {"ext_id": int(ext_id)},
            )
    print(f"Inserted/kept {len(unique_ids)} users.")

if __name__ == "__main__":
    load_users_from_files()