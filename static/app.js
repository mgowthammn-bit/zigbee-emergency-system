(() => {
  let state = null;
  let selectedNodeId = "END-101";
  let audioEnabled = false;
  let audioCtx = null;
  let alarmTimer = null;

  const $ = (id) => document.getElementById(id);

  function escapeHtml(value) {
    return String(value ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function formatUptime(sec) {
    const h = Math.floor(sec / 3600);
    const m = Math.floor((sec % 3600) / 60);
    const s = sec % 60;
    if (h > 0) return `${h}h ${m}m ${s}s`;
    if (m > 0) return `${m}m ${s}s`;
    return `${s}s`;
  }

  function playAlarmBeep() {
    if (!audioEnabled) return;
    try {
      if (!audioCtx) {
        const Ctx = window.AudioContext || window.webkitAudioContext;
        if (!Ctx) return;
        audioCtx = new Ctx();
      }
      if (audioCtx.state === "suspended") audioCtx.resume();
      const osc = audioCtx.createOscillator();
      const gain = audioCtx.createGain();
      osc.type = "sawtooth";
      osc.frequency.setValueAtTime(760, audioCtx.currentTime);
      osc.frequency.setValueAtTime(520, audioCtx.currentTime + 0.16);
      gain.gain.setValueAtTime(0.06, audioCtx.currentTime);
      gain.gain.exponentialRampToValueAtTime(0.001, audioCtx.currentTime + 0.34);
      osc.connect(gain);
      gain.connect(audioCtx.destination);
      osc.start();
      osc.stop(audioCtx.currentTime + 0.35);
    } catch {
      // Ignore autoplay errors
    }
  }

  function syncAlarmLoop(active) {
    if (active && audioEnabled) {
      if (!alarmTimer) {
        playAlarmBeep();
        alarmTimer = setInterval(playAlarmBeep, 1200);
      }
    } else if (alarmTimer) {
      clearInterval(alarmTimer);
      alarmTimer = null;
    }
  }

  async function apiPost(path, body = {}) {
    const resp = await fetch(path, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
    if (!resp.ok) {
      const err = await resp.json().catch(() => ({ error: resp.statusText }));
      console.error("API error:", err);
      alert(err.error || "Request failed");
      return null;
    }
    return resp.json();
  }

  function nodeColor(node) {
    if (!node.online) return "#475569";
    if (node.status === "alert") return "#ef4444";
    if (node.status === "acknowledged") return "#f59e0b";
    if (node.role === "coordinator") return "#a78bfa";
    if (node.role === "router") return "#38bdf8";
    return "#34d399";
  }

  function renderMesh() {
    if (!state) return;
    const linksLayer = $("linksLayer");
    const nodesLayer = $("nodesLayer");
    const byId = new Map(state.nodes.map((n) => [n.id, n]));

    linksLayer.innerHTML = state.links
      .map((l) => {
        const a = byId.get(l.from);
        const b = byId.get(l.to);
        if (!a || !b) return "";
        return `<line class="mesh-link ${l.emergency ? "emergency" : ""}" x1="${a.x}" y1="${a.y}" x2="${b.x}" y2="${b.y}" />`;
      })
      .join("");

    nodesLayer.innerHTML = state.nodes
      .map((n) => {
        const isSelected = n.id === selectedNodeId;
        const r = n.role === "coordinator" ? 3.8 : n.role === "router" ? 3.0 : 2.5;
        const color = nodeColor(n);
        const ripple = n.online && n.status === "alert"
          ? `<circle class="alert-ring" cx="${n.x}" cy="${n.y}" r="${r + 1.2}" />`
          : "";
        return `
          <g class="mesh-node ${isSelected ? "selected" : ""}" data-node="${escapeHtml(n.id)}">
            ${ripple}
            <circle class="node-ring" cx="${n.x}" cy="${n.y}" r="${r}" fill="${color}" stroke="#0f172a" stroke-width="0.4" />
            <text x="${n.x}" y="${n.y - r - 1.4}">${escapeHtml(n.id)}</text>
            <text class="node-sub" x="${n.x}" y="${n.y + r + 2.8}">${escapeHtml(n.zone)}</text>
          </g>
        `;
      })
      .join("");

    nodesLayer.querySelectorAll(".mesh-node").forEach((el) => {
      el.addEventListener("click", () => {
        selectedNodeId = el.getAttribute("data-node");
        renderMesh();
        renderInspector();
        renderTable();
      });
    });
  }

  function renderInspector() {
    if (!state) return;
    let node = state.nodes.find((n) => n.id === selectedNodeId);
    if (!node && state.nodes.length) {
      node = state.nodes[0];
      selectedNodeId = node.id;
    }
    if (!node) return;

    $("inspTitle").textContent = `${node.id} — ${node.name}`;
    $("inspSubtitle").textContent = `Zone: ${node.zone}`;

    const pill = $("inspStatusPill");
    const statusText = !node.online ? "offline" : node.status;
    pill.textContent = statusText;
    pill.className = `pill ${statusText}`;

    $("inspRole").textContent = node.role.replace("_", " ");
    $("inspParent").textContent = node.parent || "Root / None";
    $("inspRssi").textContent = node.online ? `${node.rssi} dBm` : "—";
    $("inspLqi").textContent = node.online ? `${node.lqi}/255` : "—";
    $("inspBattery").textContent = node.powered ? "AC Mains" : `${node.battery}%`;
    $("inspTemp").textContent = node.online ? `${node.temp_c} °C` : "—";
    $("inspGas").textContent = node.online ? `${node.gas_ppm} ppm` : "—";
    $("inspSmoke").textContent = node.online ? `${node.smoke_pct}%` : "—";
    $("inspIeee").textContent = node.ieee;
    $("inspModel").textContent = node.model;
    $("inspPackets").textContent = node.packets.toLocaleString();

    const toggleBtn = $("toggleOnlineBtn");
    toggleBtn.disabled = node.role === "coordinator";
    toggleBtn.textContent = node.online ? "⏻ Set Offline" : "⏻ Set Online";

    // Sparkline
    const hist = state.rssi_history || [];
    if (hist.length > 1) {
      const vals = hist.map((h) => h.rssi);
      const min = Math.min(...vals) - 2;
      const max = Math.max(...vals) + 2;
      const span = Math.max(4, max - min);
      const pts = hist
        .map((h, i) => {
          const x = (i / (hist.length - 1)) * 292 + 4;
          const y = 66 - ((h.rssi - min) / span) * 58;
          return `${x.toFixed(1)},${y.toFixed(1)}`;
        })
        .join(" ");
      $("sparkLine").setAttribute("points", pts);
      $("sparkMin").textContent = `${Math.round(min)} dBm`;
      $("sparkMax").textContent = `${Math.round(max)} dBm`;
    }
  }

  function renderAlerts() {
    if (!state) return;
    const list = $("alertsList");
    const alerts = state.alerts || [];
    $("alertCountBadge").textContent = `${alerts.length} total`;
    if (!alerts.length) {
      list.innerHTML = `<div class="empty">No emergencies triggered. Select a node and click SOS, Fire, or Gas to test the mesh.</div>`;
      return;
    }

    list.innerHTML = alerts
      .map((a) => {
        const cls = a.state === "resolved" ? "resolved" : a.state === "acknowledged" ? "acknowledged" : a.severity;
        const buttons = a.state === "resolved"
          ? `<span class="pill ok">Resolved</span>`
          : `
            ${a.state === "active" ? `<button class="btn sm warning" data-ack="${escapeHtml(a.id)}">Ack</button>` : ""}
            <button class="btn sm success" data-res="${escapeHtml(a.id)}">Resolve</button>
          `;
        return `
          <div class="alert-item ${cls}">
            <div class="alert-main">
              <div class="alert-title">
                <span class="pill ${a.state === "resolved" ? "ok" : a.severity}">${escapeHtml(a.code)}</span>
                <span>${escapeHtml(a.label)} — ${escapeHtml(a.zone)}</span>
              </div>
              <div class="alert-meta">
                <code>${escapeHtml(a.id)}</code> • Node <strong>${escapeHtml(a.node_id)}</strong> • Route: ${escapeHtml(a.route.join(" → "))} • ${a.latency_ms} ms • ${escapeHtml(a.created_at.slice(11, 19))} UTC
              </div>
            </div>
            <div class="alert-actions">${buttons}</div>
          </div>
        `;
      })
      .join("");

    list.querySelectorAll("[data-ack]").forEach((btn) => {
      btn.addEventListener("click", () => apiPost("/api/acknowledge", { alert_id: btn.getAttribute("data-ack") }));
    });
    list.querySelectorAll("[data-res]").forEach((btn) => {
      btn.addEventListener("click", () => apiPost("/api/resolve", { alert_id: btn.getAttribute("data-res") }));
    });
  }

  function renderEvents() {
    if (!state) return;
    $("eventsList").innerHTML = (state.events || [])
      .map(
        (e) => `
        <div class="event-item ev-${escapeHtml(e.level)}">
          <span class="ev-time">${escapeHtml(e.ts.slice(11, 19))}</span>
          <span class="ev-node">${escapeHtml(e.node_id)}</span>
          <span>${escapeHtml(e.message)}</span>
        </div>`
      )
      .join("");
  }

  function renderTable() {
    if (!state) return;
    const body = $("nodesTableBody");
    body.innerHTML = state.nodes
      .map((n) => {
        const status = !n.online ? "offline" : n.status;
        return `
          <tr class="${n.id === selectedNodeId ? "selected-row" : ""}" data-row="${escapeHtml(n.id)}">
            <td><strong>${escapeHtml(n.id)}</strong><br><span class="muted">${escapeHtml(n.name)}</span></td>
            <td>${escapeHtml(n.role.replace("_", " "))}</td>
            <td>${escapeHtml(n.zone)}</td>
            <td><code>${escapeHtml(n.parent || "—")}</code></td>
            <td><span class="pill ${status}">${escapeHtml(status)}</span></td>
            <td>${n.online ? `${n.rssi} dBm / ${n.lqi}` : "—"}</td>
            <td>${n.powered ? "AC" : `${n.battery}%`}</td>
            <td>${n.online ? `${n.temp_c}°C • ${n.gas_ppm}ppm • ${n.smoke_pct}%` : "—"}</td>
            <td>
              <button class="btn sm danger" data-quick-sos="${escapeHtml(n.id)}">SOS</button>
            </td>
          </tr>
        `;
      })
      .join("");

    body.querySelectorAll("tr").forEach((tr) => {
      tr.addEventListener("click", (ev) => {
        if (ev.target.closest("button")) return;
        selectedNodeId = tr.getAttribute("data-row");
        renderMesh();
        renderInspector();
        renderTable();
      });
    });

    body.querySelectorAll("[data-quick-sos]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const nid = btn.getAttribute("data-quick-sos");
        selectedNodeId = nid;
        apiPost("/api/trigger", { node_id: nid, type: "sos" });
      });
    });
  }

  function applyState(next) {
    state = next;
    $("panId").textContent = state.pan_id;
    $("channel").textContent = state.channel;
    $("uptimeLabel").textContent = `Uptime: ${formatUptime(state.uptime_s)}`;
    $("simBtn").textContent = state.sim_running ? "⏸ Pause Sim" : "▶ Resume Sim";

    const s = state.stats;
    $("kpiNodes").textContent = `${s.online_nodes}/${s.total_nodes}`;
    $("kpiOffline").textContent = `${s.offline_nodes} offline`;
    $("kpiAlerts").textContent = s.active_alerts;
    $("kpiCritical").textContent = `${s.critical_alerts} critical`;
    $("kpiLqi").textContent = s.avg_lqi;
    $("kpiLatency").textContent = `${s.avg_latency_ms} ms`;
    $("kpiPackets").textContent = `${s.total_packets.toLocaleString()} packets`;

    $("kpiAlertCard").classList.toggle("danger-state", s.active_alerts > 0);
    $("brandIcon").classList.toggle("siren", state.siren_active);

    const banner = $("alarmBanner");
    const hasOpen = s.active_alerts > 0 || state.siren_active;
    banner.classList.toggle("hidden", !hasOpen);
    if (hasOpen) {
      const top = state.alerts.find((a) => a.state !== "resolved");
      $("alarmSummary").textContent = top
        ? `${top.code}: ${top.label} in ${top.zone} (${top.node_id})`
        : "Coordinator siren / evacuation broadcast active";
    }

    syncAlarmLoop(state.siren_active);
    renderMesh();
    renderInspector();
    renderAlerts();
    renderEvents();
    renderTable();
  }

  function setConn(online, text) {
    $("connDot").className = `dot ${online ? "online" : "offline"}`;
    $("connLabel").textContent = text;
  }

  function connectStream() {
    if (!window.EventSource) {
      setConn(true, "Polling");
      setInterval(() => fetch("/api/state").then((r) => r.json()).then(applyState), 2500);
      return;
    }
    const es = new EventSource("/api/events");
    es.onopen = () => setConn(true, "Live SSE");
    es.onmessage = (ev) => {
      try {
        applyState(JSON.parse(ev.data));
      } catch (err) {
        console.error("Bad SSE frame:", err);
      }
    };
    es.onerror = () => {
      setConn(false, "Reconnecting…");
    };
  }

  // Bind controls
  $("audioBtn").addEventListener("click", () => {
    audioEnabled = !audioEnabled;
    $("audioBtn").innerHTML = audioEnabled
      ? `<span id="audioIcon">🔊</span> Sound On`
      : `<span id="audioIcon">🔇</span> Sound Off`;
    if (audioEnabled) playAlarmBeep();
    syncAlarmLoop(Boolean(state && state.siren_active));
  });

  $("simBtn").addEventListener("click", () => {
    if (!state) return;
    apiPost("/api/sim", { running: !state.sim_running });
  });

  $("resetBtn").addEventListener("click", () => {
    if (confirm("Reset simulated Zigbee mesh and clear all alerts?")) {
      apiPost("/api/sim", { reset: true });
    }
  });

  $("ackAllBtn").addEventListener("click", () => apiPost("/api/acknowledge", {}));
  $("resolveAllBtn").addEventListener("click", () => apiPost("/api/resolve", {}));

  $("toggleOnlineBtn").addEventListener("click", () => {
    if (selectedNodeId) apiPost("/api/nodes/toggle", { node_id: selectedNodeId });
  });

  document.querySelectorAll("[data-trigger]").forEach((btn) => {
    btn.addEventListener("click", () => {
      if (!selectedNodeId) return;
      apiPost("/api/trigger", {
        node_id: selectedNodeId,
        type: btn.getAttribute("data-trigger"),
      });
    });
  });

  document.querySelectorAll("[data-broadcast]").forEach((btn) => {
    btn.addEventListener("click", () => {
      apiPost("/api/broadcast", { command: btn.getAttribute("data-broadcast") });
    });
  });

  // Add Node Modal
  const modal = $("addModal");
  $("addNodeBtn").addEventListener("click", () => modal.classList.remove("hidden"));
  $("cancelModalBtn").addEventListener("click", () => modal.classList.add("hidden"));
  modal.addEventListener("click", (e) => {
    if (e.target === modal) modal.classList.add("hidden");
  });
  $("addNodeForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    const fd = new FormData(e.target);
    const res = await apiPost("/api/nodes", {
      name: fd.get("name"),
      zone: fd.get("zone"),
      role: fd.get("role"),
      x: Number(fd.get("x")),
      y: Number(fd.get("y")),
    });
    if (res && res.node) {
      selectedNodeId = res.node.id;
      e.target.reset();
      modal.classList.add("hidden");
    }
  });

  // Initial load + SSE
  fetch("/api/state")
    .then((r) => r.json())
    .then(applyState)
    .catch(() => setConn(false, "Offline"));
  connectStream();
})();
