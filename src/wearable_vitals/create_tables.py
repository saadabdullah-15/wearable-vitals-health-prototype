# src/wearable_vitals/create_tables.py
from sqlalchemy import text
from .db import get_engine

DDL = """
CREATE TABLE IF NOT EXISTS user_account (
    id              SERIAL PRIMARY KEY,
    external_id     BIGINT UNIQUE NOT NULL,
    created_at      TIMESTAMPTZ DEFAULT now()
);

CREATE TABLE IF NOT EXISTS vital_raw (
    id              SERIAL PRIMARY KEY,
    user_id         INT REFERENCES user_account(id),
    ts              TIMESTAMPTZ NOT NULL,
    metric_type     VARCHAR(50) NOT NULL,
    value           NUMERIC NOT NULL,
    unit            VARCHAR(20) NOT NULL,
    source          VARCHAR(50) NOT NULL,
    created_at      TIMESTAMPTZ DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_vital_raw_user_ts ON vital_raw (user_id, ts);
CREATE INDEX IF NOT EXISTS idx_vital_raw_metric ON vital_raw (metric_type);

CREATE TABLE IF NOT EXISTS sleep_daily (
    id                   SERIAL PRIMARY KEY,
    user_id              INT REFERENCES user_account(id),
    date                 DATE NOT NULL,
    total_sleep_records  INT,
    total_minutes_asleep INT,
    total_time_in_bed    INT,
    sleep_efficiency     NUMERIC,
    source               VARCHAR(50) NOT NULL,
    created_at           TIMESTAMPTZ DEFAULT now(),
    UNIQUE (user_id, date)
);

CREATE TABLE IF NOT EXISTS daily_summary (
    id                     SERIAL PRIMARY KEY,
    user_id                INT REFERENCES user_account(id),
    date                   DATE NOT NULL,
    avg_hr                 NUMERIC,
    max_hr                 NUMERIC,
    min_hr                 NUMERIC,
    total_steps            INT,
    total_distance_km      NUMERIC,
    very_active_minutes    INT,
    fairly_active_minutes  INT,
    lightly_active_minutes INT,
    sedentary_minutes      INT,
    calories               INT,
    total_minutes_asleep   INT,
    total_time_in_bed      INT,
    sleep_efficiency       NUMERIC,
    created_at             TIMESTAMPTZ DEFAULT now(),
    UNIQUE (user_id, date)
);

CREATE INDEX IF NOT EXISTS idx_daily_summary_user_date
    ON daily_summary (user_id, date);

CREATE TABLE IF NOT EXISTS data_quality_issue (
    id          SERIAL PRIMARY KEY,
    run_ts      TIMESTAMPTZ NOT NULL DEFAULT now(),
    user_id     INT REFERENCES user_account(id),
    date        DATE,
    rule_name   VARCHAR(100) NOT NULL,
    severity    VARCHAR(20)  NOT NULL,
    issue_count INT,
    details     JSONB
);
"""


def main():
    engine = get_engine()
    with engine.begin() as conn:
        conn.execute(text(DDL))
    print("Tables created (or already exist).")


if __name__ == "__main__":
    main()
