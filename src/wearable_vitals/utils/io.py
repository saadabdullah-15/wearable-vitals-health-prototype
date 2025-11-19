import os
import pandas as pd
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[3]
RAW_DIR = BASE_DIR / "data" / "raw"

def load_raw_csv(filename: str, **read_csv_kwargs) -> pd.DataFrame:
    """
    Wrapper around pandas.read_csv scoped to data/raw directory.
    Accepts any keyword arguments supported by pandas.read_csv.
    """
    path = RAW_DIR / filename
    return pd.read_csv(path, **read_csv_kwargs)
