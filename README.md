# LogPulse // Telemetry & System Log Anomaly Detector

LogPulse is an unsupervised machine learning application that monitors time-windowed system telemetry and application logs to detect latency spikes, error bursts, and traffic surges using **Isolation Forest** and z-score root-driver attribution.

## Features

* **Built-In Telemetry Simulator:** Generates realistic time-windowed log metrics (`request_count`, `error_rate`, `avg_latency_ms`, `p95_latency_ms`) with injected failure scenarios for instant testing.
* **Custom CSV Log Analysis:** Accepts uploaded `.csv` telemetry logs, validates required columns, computes error rates automatically when `error_count` is provided, and scores every window.
* **Unsupervised Isolation Forest Scoring:** Fits a scikit-learn `IsolationForest` model on window features, normalizes anomaly scores to a `0–100` risk scale, and lets you tune the `contamination` threshold (`0.05`–`0.30`).
* **Primary Driver Attribution:** Computes per-feature absolute z-scores across windows to identify which metric (`Traffic Volume`, `Error Rate`, `Avg Latency`, or `P95 Latency`) caused each flagged anomaly.
* **Separated Architecture:** FastAPI backend served independently from a static frontend (`index.html`, `styles.css`, and `app.js`).

## Tech Stack

* **Backend:** FastAPI, Uvicorn, Python, `pandas`, `numpy`, `scikit-learn`, `python-multipart`
* **Frontend:** HTML5, CSS3 (`styles.css`), Vanilla JavaScript (`app.js`)

## Project Structure

```text
log-anomaly-detector/
├── backend/
│   └── main.py          # FastAPI app, telemetry simulator, Isolation Forest scorer, z-score attribution
├── frontend/
│   ├── index.html       # Controls, KPI summary cards, flagged anomaly alerts, and telemetry table
│   ├── styles.css       # Dark-mode dashboard layout and table styles
│   └── app.js           # API requests and UI rendering logic
└── .gitignore
