# Zigbee Emergency System

A zero-dependency **ESP32 Zigbee Emergency Command Center** built with Python's standard library, Server-Sent Events (SSE), and an interactive web dashboard.

It simulates a self-healing Zigbee mesh network (Coordinator → Routers → End Devices), supports real-time emergency triggering/acknowledgment/resolution, and exposes a REST ingestion endpoint (`POST /api/telemetry`) for physical **ESP32-C6 / ESP32-H2** hardware.

## Features

- **Live Zigbee Mesh Topology Map** — Interactive SVG map showing Coordinator, Routers, and End Devices with dashed emergency paths.
- **Mesh Self-Healing** — Take any router offline and end devices automatically reroute to the nearest online router/coordinator.
- **Emergency Triggering & Incident Queue** — Trigger `SOS`, `Fire/Smoke`, `Gas Leak`, `Fall`, and `Mains Power Loss` alerts with route hop trace and latency.
- **Coordinator Broadcasts & Audio Alarm** — Siren test, evacuate, silence, all-clear broadcasts, and optional Web Audio alarm tone.
- **Real Hardware Ready** — Includes starter Arduino/ESP32 sketches in `firmware/` and an optional USB serial-to-HTTP bridge (`firmware/serial_bridge.py`).
- **Zero External Dependencies** — Runs directly on Python 3.10+ with no `pip install` or `npm install` required.

## Quick Start (Localhost)

```bash
python server.py
```

Then open **http://127.0.0.1:8000** in your browser.

On Windows, you can also double-click `start.bat`.

To run on a custom port:

```bash
python server.py 8080
```

## REST API Endpoints

| Method | Endpoint | Purpose |
| :--- | :--- | :--- |
| `GET` | `/api/health` | Health check |
| `GET` | `/api/state` | Full mesh snapshot (nodes, links, alerts, events, KPIs) |
| `GET` | `/api/events` | Real-time SSE stream |
| `POST` | `/api/trigger` | Trigger emergency (`node_id`, `type`, optional `detail`) |
| `POST` | `/api/acknowledge` | Acknowledge one (`alert_id`) or all active alerts |
| `POST` | `/api/resolve` | Resolve one (`alert_id`) or all alerts |
| `POST` | `/api/nodes` | Add a new router or end device to the mesh |
| `POST` | `/api/nodes/toggle` | Set a node online/offline to test mesh rerouting |
| `POST` | `/api/broadcast` | Send broadcast (`siren_test`, `evacuate`, `silence`, `all_clear`) |
| `POST` | `/api/telemetry` | Ingest JSON telemetry/emergency frames from real ESP32 hardware |
| `POST` | `/api/sim` | Pause/resume simulation (`{"running": false}`) or reset (`{"reset": true}`) |

### Example Hardware Telemetry Frame

```bash
curl -X POST http://127.0.0.1:8000/api/telemetry \
  -H "Content-Type: application/json" \
  -d '{"node_id":"END-103","gas_ppm":620,"emergency":"gas","detail":"MQ-2 threshold exceeded"}'
```

## Connecting Real ESP32 Hardware

1. Flash `firmware/esp32_coordinator.ino` to your ESP32-C6 coordinator and `firmware/esp32_end_node.ino` to an ESP32-H2/C6 sensor node (adapt the ZCL callbacks for your Zigbee stack).
2. Install `pyserial`:
   ```bash
   pip install pyserial
   ```
3. Run the bridge:
   ```bash
   python firmware/serial_bridge.py COM3 http://127.0.0.1:8000/api/telemetry
   ```

## Project Structure

```
zigbee-emergency-system/
├── server.py                      # HTTP + SSE server & mesh simulator
├── start.bat                      # Windows one-click launcher
├── static/
│   ├── index.html                 # Command center UI
│   ├── styles.css                 # Responsive dark operations theme
│   └── app.js                     # Real-time SSE client & SVG topology map
└── firmware/
    ├── esp32_coordinator.ino      # ESP32-C6 coordinator sketch
    ├── esp32_end_node.ino         # ESP32-H2/C6 sensor node sketch
    └── serial_bridge.py           # USB Serial -> HTTP telemetry bridge
```
