import io
import numpy as np
import pandas as pd
from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sklearn.ensemble import IsolationForest

app = FastAPI(title="Telemetry Log Anomaly Detector", version="1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

FEATURE_COLS = ["request_count", "error_rate", "avg_latency_ms", "p95_latency_ms"]


def generate_sample_logs(seed: int = 42, inject_anomalies: bool = True) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    rows = []
    base_time = pd.Timestamp("2026-12-03 10:00:00")

    # 30 normal time windows (e.g., 1-minute buckets)
    for i in range(30):
        ts = base_time + pd.Timedelta(minutes=i)
        req_count = int(rng.integers(110, 165))
        errors = int(rng.integers(0, 5))
        latencies = rng.normal(loc=120.0, scale=22.0, size=req_count)
        latencies = np.clip(latencies, 45.0, 260.0)
        rows.append({
            "timestamp": ts.strftime("%H:%M:%S"),
            "request_count": req_count,
            "error_count": errors,
            "avg_latency_ms": round(float(np.mean(latencies)), 1),
            "p95_latency_ms": round(float(np.percentile(latencies, 95)), 1),
        })

    if inject_anomalies:
        anomaly_specs = [
            (7, 140, 48, 410.0, 690.0),   # Error burst + latency spike
            (18, 390, 12, 265.0, 480.0),  # Traffic surge
            (25, 130, 6, 520.0, 890.0),   # Severe latency degradation
        ]
        for idx, req_c, err_c, avg_lat, p95_lat in anomaly_specs:
            rows[idx]["request_count"] = req_c
            rows[idx]["error_count"] = err_c
            rows[idx]["avg_latency_ms"] = avg_lat
            rows[idx]["p95_latency_ms"] = p95_lat

    df = pd.DataFrame(rows)
    df["error_rate"] = np.round((df["error_count"] / df["request_count"].clip(lower=1)) * 100.0, 2)
    return df


def analyze_logs_df(df: pd.DataFrame, contamination: float = 0.12) -> dict:
    required = {"timestamp", "request_count", "avg_latency_ms", "p95_latency_ms"}
    if not required.issubset(set(df.columns)):
        raise HTTPException(
            status_code=400,
            detail="CSV must contain columns: timestamp, request_count, avg_latency_ms, p95_latency_ms (and optional error_count or error_rate)."
        )

    work = df.copy()
    work["request_count"] = pd.to_numeric(work["request_count"], errors="coerce").fillna(0)
    work["avg_latency_ms"] = pd.to_numeric(work["avg_latency_ms"], errors="coerce").fillna(0)
    work["p95_latency_ms"] = pd.to_numeric(work["p95_latency_ms"], errors="coerce").fillna(0)

    if "error_rate" not in work.columns:
        if "error_count" in work.columns:
            err_c = pd.to_numeric(work["error_count"], errors="coerce").fillna(0)
            work["error_rate"] = np.round((err_c / work["request_count"].clip(lower=1)) * 100.0, 2)
        else:
            work["error_rate"] = 0.0
    else:
        work["error_rate"] = pd.to_numeric(work["error_rate"], errors="coerce").fillna(0)

    if len(work) < 6:
        raise HTTPException(status_code=400, detail="At least 6 time windows are required for anomaly detection.")

    X = work[FEATURE_COLS].to_numpy(dtype=np.float64)
    model = IsolationForest(n_estimators=120, contamination=contamination, random_state=42)
    preds = model.fit_predict(X)  # -1 = anomaly, 1 = normal
    raw_scores = -model.decision_function(X)  # higher = more anomalous

    min_s, max_s = float(np.min(raw_scores)), float(np.max(raw_scores))
    span = max(max_s - min_s, 1e-6)
    risk_scores = np.round(np.clip(((raw_scores - min_s) / span) * 100.0, 5.0, 99.0), 1)

    # Feature z-scores to identify primary anomaly driver per window
    means = np.mean(X, axis=0)
    stds = np.where(np.std(X, axis=0) < 1e-6, 1.0, np.std(X, axis=0))
    z_abs = np.abs((X - means) / stds)

    driver_labels = {
        "request_count": "Traffic Volume",
        "error_rate": "Error Rate",
        "avg_latency_ms": "Avg Latency",
        "p95_latency_ms": "P95 Latency",
    }

    windows = []
    anomalies = []
    for i in range(len(work)):
        top_feat_idx = int(np.argmax(z_abs[i]))
        top_feat = FEATURE_COLS[top_feat_idx]
        is_anom = bool(preds[i] == -1)

        entry = {
            "window_index": i + 1,
            "timestamp": str(work.iloc[i]["timestamp"]),
            "request_count": int(work.iloc[i]["request_count"]),
            "error_rate": float(work.iloc[i]["error_rate"]),
            "avg_latency_ms": float(work.iloc[i]["avg_latency_ms"]),
            "p95_latency_ms": float(work.iloc[i]["p95_latency_ms"]),
            "anomaly_score": float(risk_scores[i]),
            "is_anomaly": is_anom,
            "primary_driver": driver_labels[top_feat],
            "driver_z": round(float(z_abs[i][top_feat_idx]), 2),
        }
        windows.append(entry)
        if is_anom:
            anomalies.append(entry)

    return {
        "status": "success",
        "total_windows": len(windows),
        "anomaly_count": len(anomalies),
        "avg_p95_latency": round(float(work["p95_latency_ms"].mean()), 1),
        "max_error_rate": round(float(work["error_rate"].max()), 2),
        "windows": windows,
        "anomalies": anomalies,
    }


@app.post("/api/simulate")
async def simulate_telemetry(contamination: float = Form(default=0.12)):
    df = generate_sample_logs(seed=42, inject_anomalies=True)
    return analyze_logs_df(df, contamination=contamination)


@app.post("/api/analyze-csv")
async def analyze_csv(file: UploadFile = File(...), contamination: float = Form(default=0.12)):
    if not file.filename or not file.filename.lower().endswith(".csv"):
        raise HTTPException(status_code=400, detail="Please upload a valid .csv file.")
    content = await file.read()
    try:
        df = pd.read_csv(io.BytesIO(content))
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Could not parse CSV: {exc}") from exc
    return analyze_logs_df(df, contamination=contamination)


@app.get("/")
def health():
    return {"status": "Telemetry Log Anomaly Detector Online"}