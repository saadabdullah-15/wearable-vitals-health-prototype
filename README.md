# Wearable Vital Data Integration & Analysis - Health Monitoring Prototype

This repository houses a medical-informatics prototype that ingests Fitbit-style exports into PostgreSQL, validates the data, and exposes the cleaned dataset through both a Jupyter analysis notebook and a Streamlit dashboard. The emphasis is on longitudinal heart-rate, steps, and sleep trends plus the data-quality hurdles that appear when wearables are folded into prevention or follow-up care workflows.

> This is a technical prototype, not a medical device or decision-support tool. Do not use it for diagnosis or treatment.

## Features

- CSV -> PostgreSQL ETL pipelines for:
  - Second-level heart rate (`heartrate_seconds_merged.csv`)
  - Minute-level steps (`minuteStepsNarrow_merged.csv`)
  - Daily activity aggregates (`dailyActivity_merged.csv`)
  - Daily sleep summaries (`sleepDay_merged.csv`)
- Unified warehouse tables
  - `vital_raw` holds high-frequency vitals
  - `daily_summary` consolidates steps, calories, HR stats, and sleep metrics
  - `sleep_daily` preserves full sleep-session breakdowns
  - `data_quality_issue` records validation failures
- Quality checks covering HR gaps, out-of-range values, negative steps, inconsistencies between minute- and daily-level steps, and out-of-bounds sleep efficiency
- Analysis notebook (`notebooks/analysis.ipynb`)
  - Cohort coverage metrics and per-user summaries
  - Rolling heart-rate, steps, sleep trend plots
  - Weekly workload vs heart-rate comparisons and correlation/scatter views
  - Data quality severity counts, temporal trends, and top flagged users
- Streamlit dashboard (`app/streamlit_app.py`)
  - Sidebar filters for user, date range, and metric toggles
  - KPI tiles for HR/steps/sleep across the selected window
  - Time-series charts and a data-quality summary with drill-down

## Tech Stack

- Python 3.11, pandas, NumPy, SQLAlchemy, python-dotenv
- PostgreSQL 15+
- Streamlit, Matplotlib
- Jupyter Notebook
- pytest (optional for future tests)
- Docker / docker-compose (optional)

## Dataset

The prototype uses the Fitbit Fitness Tracker dataset from Kaggle (30 users across several weeks). Drop the original CSV exports into `data/raw` before running the ETL pipeline.

## Project Structure

```
data/
  raw/
notebooks/
  analysis.ipynb
app/
  streamlit_app.py
src/
  wearable_vitals/
    config.py
    db.py
    create_tables.py
    utils/
      io.py
    etl/
      users.py
      steps.py
      hr.py
      activity.py
      sleep.py
      hr_aggregates.py
    quality/
      checks.py
      run_quality.py
requirements.txt
.env (not committed)
```

## Setup

1. Create a virtual environment and install dependencies:

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install --upgrade pip
pip install -r requirements.txt
```

2. Configure database credentials in `.env`:

```ini
DB_HOST=localhost
DB_PORT=5432
DB_NAME=wearables
DB_USER=wearables_user
DB_PASSWORD=wearables_password
```

3. Provision PostgreSQL (example commands):

```sql
CREATE DATABASE wearables;
CREATE USER wearables_user WITH PASSWORD 'wearables_password';
GRANT CONNECT, TEMP ON DATABASE wearables TO wearables_user;
\c wearables
GRANT USAGE ON SCHEMA public TO wearables_user;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO wearables_user;
```

4. Create the schema:

```powershell
python -m src.wearable_vitals.create_tables
```

5. Place the Fitbit CSVs into `data/raw`.

## Running the Pipeline

Load the warehouse tables (scripts are idempotent):

```powershell
python -m src.wearable_vitals.etl.users
python -m src.wearable_vitals.etl.steps
python -m src.wearable_vitals.etl.hr
python -m src.wearable_vitals.etl.activity
python -m src.wearable_vitals.etl.sleep
python -m src.wearable_vitals.etl.hr_aggregates
```

Then execute the data-quality routines:

```powershell
python -m src.wearable_vitals.quality.run_quality
```

## Exploration Interfaces

- **Notebook** - Open `notebooks/analysis.ipynb` (JupyterLab/VS Code). Set `WEARABLES_DATABASE_URL` if you want to override the default connection string. The notebook highlights cohort coverage, per-user trends, weekly workload vs HR, and quality issue overviews.
- **Streamlit dashboard** - Run `streamlit run app/streamlit_app.py`. Use the sidebar to pick a participant, adjust the date window, toggle metrics, and review quality issues in the selected range.

## Future Work

- Map the schema to Open mHealth / FHIR profiles for easier interoperability.
- Join with clinical/EHR data to correlate wearable trends with outcomes.
- Add authentication, user management, and alerting to the Streamlit app.
- Orchestrate ETL + checks with Prefect/Dagster and back with automated tests.
