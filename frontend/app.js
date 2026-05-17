const API_BASE = "http://127.0.0.1:8000/api";

// Fetch state and update visuals
async function updateDashboard() {
    try {
        const response = await fetch(`${API_BASE}/status`);
        const data = await response.json();

        // 1. Update Global Metrics
        document.getElementById("globalCount").innerText = `Total Requests Processed: ${data.metrics.total_processed}`;

        // 2. Render Server Cards Dynamic Display
        const serverGrid = document.getElementById("serverGrid");
        serverGrid.innerHTML = ""; 

        data.servers.forEach(server => {
            const loadPercentage = Math.min(((server.load / server.capacity) * 100), 100).toFixed(1);
            const isOver = server.status === "OVERLOADED";
            const barColor = isOver ? "#f87171" : (loadPercentage > 70 ? "#fbbf24" : "#4ade80");

            const card = document.createElement("div");
            card.className = "server-card";
            card.innerHTML = `
                <div style="display:flex; justify-content:space-between; align-items:center;">
                    <h3>💾 ${server.name}</h3>
                    <span class="status-badge ${isOver ? 'status-overloaded' : 'status-healthy'}">${server.status}</span>
                </div>
                <p>Load Strain: <strong>${server.load.toFixed(1)} / ${server.capacity} Active Jobs</strong></p>
                <div class="progress-bar-container">
                    <div class="progress-bar" style="width: ${loadPercentage}%; background-color: ${barColor}"></div>
                </div>
                <small style="display:block; margin-top:8px; color:#94a3b8">${loadPercentage}% utilization metric</small>
            `;
            serverGrid.appendChild(card);
        });

        // 3. Render Historical logs
        const logTableBody = document.getElementById("logTableBody");
        if(data.history.length === 0) return;
        
        logTableBody.innerHTML = "";
        data.history.forEach(log => {
            const tr = document.createElement("tr");
            tr.innerHTML = `
                <td>#${log.request_id}</td>
                <td style="font-weight:bold; color:#38bdf8">${log.routed_to}</td>
                <td>⏱️ ${log.latency_ms} ms</td>
                <td style="color:${log.reward_given >= 0 ? '#4ade80':'#f87171'}">${log.reward_given}</td>
                <td><span class="status-badge ${log.was_overloaded ? 'status-overloaded':'status-healthy'}">${log.was_overloaded ? 'FAILED':'SUCCESS'}</span></td>
            `;
            logTableBody.appendChild(tr);
        });

    } catch (error) {
        console.error("Connection drops tracking backend application:", error);
    }
}

// Fire a simulated traffic load burst 
document.getElementById("sendRequestBtn").addEventListener("click", async () => {
    try {
        await fetch(`${API_BASE}/request`, { method: "POST" });
        updateDashboard();
    } catch (e) { console.error("Endpoint transaction issue:", e); }
});

// Continuously poll the status metrics tracking active systems background processing
setInterval(updateDashboard, 1000);
window.onload = updateDashboard;