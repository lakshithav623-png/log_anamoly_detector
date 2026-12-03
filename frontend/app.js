const API_BASE = "http://127.0.0.1:8000";

const contamSlider = document.getElementById("contam-slider");
const contamVal = document.getElementById("contam-val");
const simBtn = document.getElementById("sim-btn");
const csvForm = document.getElementById("csv-form");

contamSlider.addEventListener("input", (e) => {
    contamVal.textContent = e.target.value;
});

function renderReport(data) {
    document.getElementById("m-total").textContent = data.total_windows;
    document.getElementById("m-anomalies").textContent = data.anomaly_count;
    document.getElementById("m-latency").textContent = `${data.avg_p95_latency} ms`;
    document.getElementById("m-errors").textContent = `${data.max_error_rate}%`;

    const anomList = document.getElementById("anomalies-list");
    if (!data.anomalies || data.anomalies.length === 0) {
        anomList.innerHTML = `<p class="empty-state">No anomalies detected at current contamination setting.</p>`;
    } else {
        anomList.innerHTML = data.anomalies
            .map(
                (a) => `
                <div class="anomaly-card">
                    <div>
                        <span class="anomaly-title">[${a.timestamp}] Risk ${a.anomaly_score}/100</span>
                        <span class="anomaly-meta"> &bull; Driver: <strong>${a.primary_driver}</strong> (z=${a.driver_z})</span>
                    </div>
                    <div class="anomaly-meta">
                        Reqs: ${a.request_count} | Err: ${a.error_rate}% | P95: ${a.p95_latency_ms}ms
                    </div>
                </div>
            `
            )
            .join("");
    }

    const tbody = document.getElementById("windows-tbody");
    tbody.innerHTML = data.windows
        .map(
            (w) => `
            <tr class="${w.is_anomaly ? "row-anom" : ""}">
                <td>${w.timestamp}</td>
                <td>${w.request_count}</td>
                <td>${w.error_rate}%</td>
                <td>${w.avg_latency_ms}</td>
                <td>${w.p95_latency_ms}</td>
                <td>${w.anomaly_score}</td>
                <td class="${w.is_anomaly ? "pill-anom" : "pill-ok"}">${w.is_anomaly ? "ANOMALY" : "NORMAL"}</td>
            </tr>
        `
        )
        .join("");
}

simBtn.addEventListener("click", async () => {
    simBtn.disabled = true;
    simBtn.textContent = "Scoring Windows...";
    const formData = new FormData();
    formData.append("contamination", contamSlider.value);

    try {
        const res = await fetch(`${API_BASE}/api/simulate`, { method: "POST", body: formData });
        const data = await res.json();
        if (!res.ok) throw new Error(data.detail || "Simulation failed");
        renderReport(data);
    } catch (err) {
        alert(err.message);
    } finally {
        simBtn.disabled = false;
        simBtn.textContent = "Run Simulated Telemetry";
    }
});

csvForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    const fileInput = document.getElementById("csv-file");
    if (!fileInput.files[0]) return;

    const csvBtn = document.getElementById("csv-btn");
    csvBtn.disabled = true;
    csvBtn.textContent = "Analyzing...";

    const formData = new FormData();
    formData.append("file", fileInput.files[0]);
    formData.append("contamination", contamSlider.value);

    try {
        const res = await fetch(`${API_BASE}/api/analyze-csv`, { method: "POST", body: formData });
        const data = await res.json();
        if (!res.ok) throw new Error(data.detail || "CSV analysis failed");
        renderReport(data);
    } catch (err) {
        alert(err.message);
    } finally {
        csvBtn.disabled = false;
        csvBtn.textContent = "Analyze CSV Logs";
    }
});