import numpy as np
import pandas as pd

COLUMN_NAMES = (
    ["unit_number", "time_in_cycles", "op_setting_1", "op_setting_2", "op_setting_3"]
    + [f"sensor_{i}" for i in range(1, 22)]
)

# ADR-001 & ADR-002 kapsamında çıkarılan sabit ve yüksek korelasyonlu sensörler
DROP_SENSORS = [
    "sensor_1", "sensor_5", "sensor_6", "sensor_10",
    "sensor_14", "sensor_16", "sensor_18", "sensor_19"
]

ACTIVE_SENSORS = [
    f"sensor_{i}" for i in range(1, 22)
    if f"sensor_{i}" not in DROP_SENSORS
]


def load_raw_data(train_path: str, test_path: str, rul_path: str):
    df_train = pd.read_csv(train_path, sep=r"\s+", header=None, names=COLUMN_NAMES)
    df_test = pd.read_csv(test_path, sep=r"\s+", header=None, names=COLUMN_NAMES)
    df_rul = pd.read_csv(rul_path, sep=r"\s+", header=None, names=["RUL"])
    return df_train, df_test, df_rul


def compute_train_rul(df_train: pd.DataFrame, clip_upper: int = 125) -> pd.DataFrame:
    df = df_train.copy()
    max_cycles = df.groupby("unit_number")["time_in_cycles"].max().reset_index()
    max_cycles.columns = ["unit_number", "max_cycle"]
    df = df.merge(max_cycles, on="unit_number", how="left")
    df["RUL"] = df["max_cycle"] - df["time_in_cycles"]
    # ADR-003: Piecewise linear RUL clipping
    df["RUL_target"] = df["RUL"].clip(upper=clip_upper)
    return df.drop(columns=["max_cycle"])


def engineer_features(df: pd.DataFrame, window: int = 10) -> pd.DataFrame:
    df = df.copy()
    cols_to_drop = [c for c in DROP_SENSORS if c in df.columns]
    df = df.drop(columns=cols_to_drop)

    for sensor in ACTIVE_SENSORS:
        grouped = df.groupby("unit_number")[sensor]

        # Rolling Mean (ADR-004)
        df[f"{sensor}_rolling_mean_{window}"] = (
            grouped.rolling(window=window, min_periods=1)
            .mean()
            .reset_index(level=0, drop=True)
        )

        # Rolling Std (ADR-005)
        df[f"{sensor}_rolling_std_{window}"] = (
            grouped.rolling(window=window, min_periods=1)
            .std()
            .fillna(0.0)
            .reset_index(level=0, drop=True)
        )

        # Rolling Linear Trend
        df[f"{sensor}_trend_{window}"] = grouped.transform(
            lambda x: x.rolling(window=window, min_periods=2).apply(
                lambda y: np.polyfit(np.arange(len(y)), y, 1)[0], raw=True
            )
        ).fillna(0.0)

    return df


def get_feature_columns(df: pd.DataFrame) -> list:
    return [col for col in df.columns if col.startswith("sensor_")]