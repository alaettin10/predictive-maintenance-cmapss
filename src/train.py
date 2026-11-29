import os
import joblib
import numpy as np
import xgboost as xgb
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error
from sklearn.model_selection import GroupKFold

from preprocess import (
    compute_train_rul,
    engineer_features,
    get_feature_columns,
    load_raw_data,
)

DATA_DIR = "data/raw"
MODEL_DIR = "models"


def select_top_features(X, y, top_k: int = 30) -> list:
    rf = RandomForestRegressor(
        n_estimators=200, max_depth=10, min_samples_leaf=5, random_state=42, n_jobs=-1
    )
    rf.fit(X, y)
    importances = dict(zip(X.columns, rf.feature_importances_))
    sorted_features = sorted(importances, key=importances.get, reverse=True)
    return sorted_features[:top_k]


def train_and_evaluate():
    df_train, df_test, df_rul = load_raw_data(
        os.path.join(DATA_DIR, "train_FD001.txt"),
        os.path.join(DATA_DIR, "test_FD001.txt"),
        os.path.join(DATA_DIR, "RUL_FD001.txt"),
    )

    df_train = compute_train_rul(df_train, clip_upper=125)
    df_train_feat = engineer_features(df_train, window=10)
    df_test_feat = engineer_features(df_test, window=10)

    all_features = get_feature_columns(df_train_feat)
    X = df_train_feat[all_features]
    y = df_train_feat["RUL_target"]
    groups = df_train_feat["unit_number"]

    top_30_features = select_top_features(X, y, top_k=30)
    X_top30 = X[top_30_features]

    gkf = GroupKFold(n_splits=5)
    mae_scores, rmse_scores = [], []

    xgb_params = {
        "n_estimators": 200,
        "max_depth": 3,
        "learning_rate": 0.03,
        "subsample": 1.0,
        "colsample_bytree": 0.6,
        "random_state": 42,
        "n_jobs": -1,
        "objective": "reg:squarederror",
    }

    for train_idx, val_idx in gkf.split(X_top30, y, groups=groups):
        model = xgb.XGBRegressor(**xgb_params)
        model.fit(X_top30.iloc[train_idx], y.iloc[train_idx])
        preds = model.predict(X_top30.iloc[val_idx])
        mae_scores.append(mean_absolute_error(y.iloc[val_idx], preds))
        rmse_scores.append(np.sqrt(mean_squared_error(y.iloc[val_idx], preds)))

    print(f"5-Fold CV MAE : {np.mean(mae_scores):.3f}")
    print(f"5-Fold CV RMSE: {np.mean(rmse_scores):.3f}")

    # Final model eğitimi
    final_model = xgb.XGBRegressor(**xgb_params)
    final_model.fit(X_top30, y)

    # Test seti son cycle değerlendirmesi (NASA CMAPSS standardı)
    last_cycle_test = df_test_feat.groupby("unit_number").last().reset_index()
    test_preds = final_model.predict(last_cycle_test[top_30_features])
    actual_test_rul = df_rul["RUL"].clip(upper=125).values

    print(f"Test Last-Cycle MAE : {mean_absolute_error(actual_test_rul, test_preds):.3f}")
    print(f"Test Last-Cycle RMSE: {np.sqrt(mean_squared_error(actual_test_rul, test_preds)):.3f}")

    os.makedirs(MODEL_DIR, exist_ok=True)
    artifact = {"model": final_model, "features": top_30_features}
    joblib.dump(artifact, os.path.join(MODEL_DIR, "xgb_rul_model.joblib"))
    print("Model kaydedildi: models/xgb_rul_model.joblib")


if __name__ == "__main__":
    train_and_evaluate()
