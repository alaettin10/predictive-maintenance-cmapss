import os
from typing import List
import joblib
import pandas as pd
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from src.preprocess import engineer_features

app = FastAPI(
    title="Turbofan Engine RUL Prediction API",
    description="NASA C-MAPSS tabanlı Kestirimci Bakım (Predictive Maintenance) servisi",
    version="1.0.0",
)

MODEL_PATH = os.path.join("models", "xgb_rul_model.joblib")
artifact = joblib.load(MODEL_PATH) if os.path.exists(MODEL_PATH) else None


class SensorReading(BaseModel):
    unit_number: int = 1
    time_in_cycles: int = 1
    op_setting_1: float = -0.0007
    op_setting_2: float = -0.0004
    op_setting_3: float = 100.0
    sensor_1: float = 518.67
    sensor_2: float = 641.82
    sensor_3: float = 1589.70
    sensor_4: float = 1400.60
    sensor_5: float = 14.62
    sensor_6: float = 21.61
    sensor_7: float = 554.36
    sensor_8: float = 2388.06
    sensor_9: float = 9046.19
    sensor_10: float = 1.30
    sensor_11: float = 47.47
    sensor_12: float = 521.66
    sensor_13: float = 2388.02
    sensor_14: float = 8138.62
    sensor_15: float = 8.4195
    sensor_16: float = 0.03
    sensor_17: float = 392.0
    sensor_18: float = 2388.0
    sensor_19: float = 100.0
    sensor_20: float = 39.06
    sensor_21: float = 23.4190


class PredictionRequest(BaseModel):
    cycles: List[SensorReading]


@app.get("/")
def root():
    return {
        "message": "Turbofan Engine RUL Prediction API aktif.",
        "docs_url": "http://127.0.0.1:8000/docs",
    }


@app.get("/health")
def health_check():
    return {"status": "ok", "model_loaded": artifact is not None}


@app.post("/predict")
def predict_rul(request: PredictionRequest):
    if artifact is None:
        raise HTTPException(
            status_code=503,
            detail="Model dosyası bulunamadı. Önce python src/train.py çalıştırın.",
        )
    if not request.cycles:
        raise HTTPException(
            status_code=400, detail="En az 1 cycle sensör verisi gönderilmelidir."
        )

    df_input = pd.DataFrame([c.model_dump() for c in request.cycles])
    df_feat = engineer_features(df_input, window=10)

    latest_row = df_feat.iloc[[-1]][artifact["features"]]
    predicted_rul = float(artifact["model"].predict(latest_row)[0])

    if predicted_rul <= 20:
        status = "CRITICAL - Acil Bakım Gerekli"
    elif predicted_rul <= 50:
        status = "WARNING - Yakın Takip"
    else:
        status = "HEALTHY - Normal Çalışma"

    return {
        "unit_number": int(df_input["unit_number"].iloc[-1]),
        "current_cycle": int(df_input["time_in_cycles"].iloc[-1]),
        "predicted_rul_cycles": round(predicted_rul, 2),
        "maintenance_status": status,
    }