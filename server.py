#!/usr/bin/env python3
"""
Zigbee Emergency System - Localhost Command Center & Mesh Simulator
Zero-dependency Python 3 server using only the standard library.
Supports live SSE updates, simulated ESP32 Zigbee mesh self-healing,
emergency triggering/acknowledgment/resolution, and real hardware telemetry ingestion.
"""

from __future__ import annotations

import json
import math
import os
import queue
import random
import signal
import sys
import threading
import time
from datetime import datetime, timezone
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"
DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = int(os.environ.get("PORT", "8000"))

EMERGENCY_TYPES = {
    "sos": {"label": "SOS Panic Button", "severity": "critical", "code": "SOS"},
    "fire": {"label": "Fire / Smoke Detected", "severity": "critical", "code": "FIRE"},
    "gas": {"label": "Gas Leak (CO/LPG)", "severity": "critical", "code": "GAS"},
    "fall": {"label": "Fall / Impact Detected", "severity": "high", "code": "FALL"},
    "power_loss": {"label": "Mains Power Loss", "severity": "warning", "code": "PWR"},
}


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def make_default_nodes() -> list[dict[str, Any]]:
    return [
        {
            "id": "COORD-00",
            "name": "Central Coordinator",
            "role": "coordinator",
            "zone": "Control Room",
            "x": 50,
            "y": 50,
            "online": True,
            "battery": 100,
            "powered": True,
            "rssi": -32,
            "lqi": 255,
            "temp_c": 31.2,
            "gas_ppm": 18,
            "smoke_pct": 1.2,
            "parent": None,
            "status": "normal",
            "last_seen": utc_now_iso(),
            "ieee": "00:12:4B:00:29:A1:00:00",
            "model": "ESP32-C6 Coordinator",
            "packets": 0,
        },
        {
            "id": "RTR-01",
            "name": "North Wing Router",
            "role": "router",
            "zone": "North Corridor",
            "x": 32,
            "y": 28,
            "online": True,
            "battery": 100,
            "powered": True,
            "rssi": -49,
            "lqi": 218,
            "temp_c": 26.8,
            "gas_ppm": 24,
            "smoke_pct": 1.5,
            "parent": "COORD-00",
            "status": "normal",
            "last_seen": utc_now_iso(),
            "ieee": "00:12:4B:00:29:A1:01:01",
            "model": "ESP32-C6 Router",
            "packets": 0,
        },
        {
            "id": "RTR-02",
            "name": "East Hall Router",
            "role": "router",
            "zone": "East Hallway",
            "x": 70,
            "y": 30,
            "online": True,
            "battery": 100,
            "powered": True,
            "rssi": -53,
            "lqi": 205,
            "temp_c": 27.4,
            "gas_ppm": 29,
            "smoke_pct": 2.0,
            "parent": "COORD-00",
            "status": "normal",
            "last_seen": utc_now_iso(),
            "ieee": "00:12:4B:00:29:A1:01:02",
            "model": "ESP32-C6 Router",
            "packets": 0,
        },
        {
            "id": "RTR-03",
            "name": "South Lobby Router",
            "role": "router",
            "zone": "Main Lobby",
            "x": 52,
            "y": 76,
            "online": True,
            "battery": 100,
            "powered": True,
            "rssi": -46,
            "lqi": 226,
            "temp_c": 25.9,
            "gas_ppm": 21,
            "smoke_pct": 1.0,
            "parent": "COORD-00",
            "status": "normal",
            "last_seen": utc_now_iso(),
            "ieee": "00:12:4B:00:29:A1:01:03",
            "model": "ESP32-C6 Router",
            "packets": 0,
        },
        {
            "id": "END-101",
            "name": "Lab A Smoke Sensor",
            "role": "end_device",
            "zone": "Lab A",
            "x": 14,
            "y": 20,
            "online": True,
            "battery": 94,
            "powered": False,
            "rssi": -61,
            "lqi": 188,
            "temp_c": 24.5,
            "gas_ppm": 22,
            "smoke_pct": 1.1,
            "parent": "RTR-01",
            "status": "normal",
            "last_seen": utc_now_iso(),
            "ieee": "00:12:4B:00:29:A1:02:01",
            "model": "ESP32-H2 Fire/Smoke",
            "packets": 0,
        },
        {
            "id": "END-102",
            "name": "Ward 2 Panic Button",
            "role": "end_device",
            "zone": "Ward 2",
            "x": 18,
            "y": 54,
            "online": True,
            "battery": 88,
            "powered": False,
            "rssi": -64,
            "lqi": 176,
            "temp_c": 23.8,
            "gas_ppm": 19,
            "smoke_pct": 0.9,
            "parent": "RTR-01",
            "status": "normal",
            "last_seen": utc_now_iso(),
            "ieee": "00:12:4B:00:29:A1:02:02",
            "model": "ESP32-H2 SOS Button",
            "packets": 0,
        },
        {
            "id": "END-103",
            "name": "Boiler Gas Sensor",
            "role": "end_device",
            "zone": "Utility Room",
            "x": 86,
            "y": 18,
            "online": True,
            "battery": 79,
            "powered": False,
            "rssi": -68,
            "lqi": 162,
            "temp_c": 29.7,
            "gas_ppm": 45,
            "smoke_pct": 1.8,
            "parent": "RTR-02",
            "status": "normal",
            "last_seen": utc_now_iso(),
            "ieee": "00:12:4B:00:29:A1:02:03",
            "model": "ESP32-H2 Gas MQ-2",
            "packets": 0,
        },
        {
            "id": "END-104",
            "name": "Stairwell B Beacon",
            "role": "end_device",
            "zone": "Stairwell B",
            "x": 84,
            "y": 60,
            "online": True,
            "battery": 91,
            "powered": False,
            "rssi": -63,
            "lqi": 181,
            "temp_c": 24.1,
            "gas_ppm": 20,
            "smoke_pct": 1.0,
            "parent": "RTR-02",
            "status": "normal",
            "last_seen": utc_now_iso(),
            "ieee": "00:12:4B:00:29:A1:02:04",
            "model": "ESP32-H2 Fall/SOS",
            "packets": 0,
        },
        {
            "id": "END-105",
            "name": "Gate Exit Call Point",
            "role": "end_device",
            "zone": "South Exit",
            "x": 34,
            "y": 87,
            "online": True,
            "battery": 83,
            "powered": False,
            "rssi": -58,
            "lqi": 193,
            "temp_c": 25.0,
            "gas_ppm": 26,
            "smoke_pct": 1.3,
            "parent": "RTR-03",
            "status": "normal",
            "last_seen": utc_now_iso(),
            "ieee": "00:12:4B:00:29:A1:02:05",
            "model": "ESP32-H2 Call Point",
            "packets": 0,
        },
        {
            "id": "END-106",
            "name": "Parking SOS Post",
            "role": "end_device",
            "zone": "Parking Bay",
            "x": 74,
            "y": 86,
            "online": True,
            "battery": 72,
            "powered": False,
            "rssi": -71,
            "lqi": 148,
            "temp_c": 26.2,
            "gas_ppm": 35,
            "smoke_pct": 1.4,
            "parent": "RTR-03",
            "status": "normal",
            "last_seen": utc_now_iso(),
            "ieee": "00:12:4B:00:29:A1:02:06",
            "model": "ESP32-H2 SOS Post",
            "packets": 0,
        },
    ]


class ZigbeeMeshState:
    def __init__(self) -> None:
        self.lock = threading.RLock()
        self.subscribers: list[queue.Queue[str]] = []
        self.reset(notify=False)

    def reset(self, notify: bool = True) -> None:
        with self.lock:
            self.nodes: list[dict[str, Any]] = make_default_nodes()
            self.alerts: list[dict[str, Any]] = []
            self.events: list[dict[str, Any]] = []
            self.rssi_history: list[dict[str, Any]] = []
            self.sim_running = True
            self.sim_tick = 0
            self.pan_id = "0x1A62"
            self.channel = 15
            self.siren_active = False
            self.broadcast_state = "idle"
            self.alert_seq = 1
            self.event_seq = 1
            self.total_packets = 0
            self.avg_latency_ms = 24.0
            self.started_at = time.time()
            self._recompute_routes_locked()
            self._log_event_locked("system", "COORD-00", "Zigbee mesh coordinator initialized on Channel 15 (PAN 0x1A62)")
        if notify:
            self.publish()

    def _find_node_locked(self, node_id: str) -> dict[str, Any] | None:
        for node in self.nodes:
            if node["id"] == node_id:
                return node
        return None

    def _log_event_locked(self, level: str, node_id: str, message: str) -> None:
        self.events.insert(
            0,
            {
                "id": self.event_seq,
                "ts": utc_now_iso(),
                "level": level,
                "node_id": node_id,
                "message": message,
            },
        )
        self.event_seq += 1
        del self.events[80:]

    def _dist(self, a: dict[str, Any], b: dict[str, Any]) -> float:
        return math.hypot(a["x"] - b["x"], a["y"] - b["y"])

    def _recompute_routes_locked(self) -> None:
        coord = next((n for n in self.nodes if n["role"] == "coordinator"), None)
        online_routers = [n for n in self.nodes if n["role"] == "router" and n["online"]]

        for node in self.nodes:
            if node["role"] == "coordinator":
                node["parent"] = None
                continue
            if not node["online"]:
                node["parent"] = None
                continue
            if node["role"] == "router":
                if coord and coord["online"]:
                    node["parent"] = coord["id"]
                else:
                    node["parent"] = None
                continue

            # End device picks nearest online router (or coordinator if closer/only option)
            candidates = list(online_routers)
            if coord and coord["online"]:
                candidates.append(coord)
            if not candidates:
                node["parent"] = None
                continue
            best = min(candidates, key=lambda c: self._dist(node, c))
            old_parent = node.get("parent")
            node["parent"] = best["id"]
            if old_parent and old_parent != best["id"]:
                self._log_event_locked(
                    "routing",
                    node["id"],
                    f"Mesh self-healed: {node['id']} rerouted from {old_parent} to {best['id']}",
                )

    def _route_path_locked(self, node_id: str) -> list[str]:
        path: list[str] = []
        seen: set[str] = set()
        current = self._find_node_locked(node_id)
        while current and current["id"] not in seen:
            path.append(current["id"])
            seen.add(current["id"])
            parent_id = current.get("parent")
            if not parent_id:
                break
            current = self._find_node_locked(parent_id)
        return path

    def snapshot(self) -> dict[str, Any]:
        with self.lock:
            online_count = sum(1 for n in self.nodes if n["online"])
            active_alerts = [a for a in self.alerts if a["state"] != "resolved"]
            critical_count = sum(1 for a in active_alerts if a["severity"] == "critical" and a["state"] == "active")
            avg_lqi = (
                round(sum(n["lqi"] for n in self.nodes if n["online"]) / online_count)
                if online_count
                else 0
            )
            links = []
            for n in self.nodes:
                if n.get("parent"):
                    parent = self._find_node_locked(n["parent"])
                    if parent and n["online"] and parent["online"]:
                        links.append(
                            {
                                "from": n["id"],
                                "to": parent["id"],
                                "lqi": n["lqi"],
                                "rssi": n["rssi"],
                                "emergency": n["status"] in ("alert", "acknowledged"),
                            }
                        )
            return {
                "timestamp": utc_now_iso(),
                "uptime_s": int(time.time() - self.started_at),
                "pan_id": self.pan_id,
                "channel": self.channel,
                "sim_running": self.sim_running,
                "siren_active": self.siren_active,
                "broadcast_state": self.broadcast_state,
                "stats": {
                    "total_nodes": len(self.nodes),
                    "online_nodes": online_count,
                    "offline_nodes": len(self.nodes) - online_count,
                    "active_alerts": len(active_alerts),
                    "critical_alerts": critical_count,
                    "avg_lqi": avg_lqi,
                    "avg_latency_ms": round(self.avg_latency_ms, 1),
                    "total_packets": self.total_packets,
                },
                "nodes": [dict(n) for n in self.nodes],
                "links": links,
                "alerts": [dict(a) for a in self.alerts[:30]],
                "events": [dict(e) for e in self.events[:40]],
                "rssi_history": list(self.rssi_history[-30:]),
                "emergency_types": EMERGENCY_TYPES,
            }

    def subscribe(self) -> queue.Queue[str]:
        q: queue.Queue[str] = queue.Queue(maxsize=10)
        with self.lock:
            self.subscribers.append(q)
        return q

    def unsubscribe(self, q: queue.Queue[str]) -> None:
        with self.lock:
            if q in self.subscribers:
                self.subscribers.remove(q)

    def publish(self) -> None:
        payload = json.dumps(self.snapshot(), separators=(",", ":"))
        with self.lock:
            dead: list[queue.Queue[str]] = []
            for q in self.subscribers:
                try:
                    q.put_nowait(payload)
                except queue.Full:
                    try:
                        q.get_nowait()
                        q.put_nowait(payload)
                    except queue.Empty:
                        dead.append(q)
            for q in dead:
                if q in self.subscribers:
                    self.subscribers.remove(q)

    def tick(self) -> None:
        with self.lock:
            if not self.sim_running:
                return
            self.sim_tick += 1
            now = utc_now_iso()
            rssi_vals = []
            for node in self.nodes:
                if not node["online"]:
                    continue
                node["last_seen"] = now
                node["packets"] += random.randint(1, 3)
                self.total_packets += 1
                # Subtle realistic jitter
                node["rssi"] = max(-92, min(-30, node["rssi"] + random.choice([-1, 0, 0, 1])))
                node["lqi"] = max(80, min(255, int(255 - max(0, (-node["rssi"] - 32)) * 2.3)))
                node["temp_c"] = round(max(18.0, min(42.0, node["temp_c"] + random.uniform(-0.15, 0.15))), 1)
                if node["status"] == "normal":
                    node["gas_ppm"] = max(12, min(65, node["gas_ppm"] + random.randint(-2, 2)))
                    node["smoke_pct"] = round(max(0.5, min(4.5, node["smoke_pct"] + random.uniform(-0.2, 0.2))), 1)
                elif any(a["node_id"] == node["id"] and a["type"] == "gas" and a["state"] != "resolved" for a in self.alerts):
                    node["gas_ppm"] = min(980, max(420, node["gas_ppm"] + random.randint(-15, 30)))
                elif any(a["node_id"] == node["id"] and a["type"] == "fire" and a["state"] != "resolved" for a in self.alerts):
                    node["smoke_pct"] = round(min(92.0, max(48.0, node["smoke_pct"] + random.uniform(-2.0, 4.0))), 1)
                    node["temp_c"] = round(min(84.0, max(54.0, node["temp_c"] + random.uniform(-0.5, 1.5))), 1)
                if not node["powered"] and self.sim_tick % 25 == 0:
                    node["battery"] = max(5, node["battery"] - 1)
                rssi_vals.append(node["rssi"])

            active_critical = any(a["state"] == "active" and a["severity"] == "critical" for a in self.alerts)
            target_latency = 19.0 + (18.0 if active_critical else 0.0) + random.uniform(-3.0, 4.5)
            self.avg_latency_ms = round(max(12.0, target_latency), 1)
            avg_rssi = round(sum(rssi_vals) / len(rssi_vals), 1) if rssi_vals else -95.0
            self.rssi_history.append(
                {
                    "t": now[11:19],
                    "rssi": avg_rssi,
                    "latency": self.avg_latency_ms,
                }
            )
            del self.rssi_history[:-30]
        self.publish()

    def trigger_emergency(self, node_id: str, alert_type: str, detail: str = "") -> dict[str, Any]:
        if alert_type not in EMERGENCY_TYPES:
            raise ValueError(f"Unknown emergency type: {alert_type}")
        meta = EMERGENCY_TYPES[alert_type]
        with self.lock:
            node = self._find_node_locked(node_id)
            if not node:
                raise KeyError(f"Node not found: {node_id}")
            if not node["online"]:
                node["online"] = True
                self._recompute_routes_locked()
            route = self._route_path_locked(node_id)
            hops = max(0, len(route) - 1)
            latency_ms = round(14 + hops * 11.5 + random.uniform(1.0, 6.0), 1)
            node["status"] = "alert"
            node["last_seen"] = utc_now_iso()
            if alert_type == "fire":
                node["smoke_pct"] = 68.4
                node["temp_c"] = 61.2
            elif alert_type == "gas":
                node["gas_ppm"] = 580
            elif alert_type == "power_loss":
                node["powered"] = False

            alert = {
                "id": f"ALT-{self.alert_seq:04d}",
                "node_id": node["id"],
                "node_name": node["name"],
                "zone": node["zone"],
                "type": alert_type,
                "label": meta["label"],
                "code": meta["code"],
                "severity": meta["severity"],
                "state": "active",
                "detail": detail or f"{meta['label']} triggered in {node['zone']}",
                "route": route,
                "hops": hops,
                "latency_ms": latency_ms,
                "created_at": utc_now_iso(),
                "acknowledged_at": None,
                "resolved_at": None,
            }
            self.alert_seq += 1
            self.alerts.insert(0, alert)
            self.total_packets += max(1, hops)
            if meta["severity"] == "critical":
                self.siren_active = True
            self._log_event_locked(
                "critical" if meta["severity"] == "critical" else "warning",
                node["id"],
                f"{alert['id']} {meta['code']} in {node['zone']} via {' -> '.join(route)} ({latency_ms} ms)",
            )
        self.publish()
        return alert

    def acknowledge_alert(self, alert_id: str | None = None) -> int:
        changed = 0
        with self.lock:
            now = utc_now_iso()
            for alert in self.alerts:
                if alert["state"] == "active" and (alert_id is None or alert["id"] == alert_id):
                    alert["state"] = "acknowledged"
                    alert["acknowledged_at"] = now
                    changed += 1
                    node = self._find_node_locked(alert["node_id"])
                    if node and node["status"] == "alert":
                        node["status"] = "acknowledged"
                    self._log_event_locked("info", alert["node_id"], f"{alert['id']} acknowledged by operator")
            if not any(a["state"] == "active" and a["severity"] == "critical" for a in self.alerts):
                self.siren_active = False
        if changed:
            self.publish()
        return changed

    def resolve_alert(self, alert_id: str | None = None) -> int:
        changed = 0
        with self.lock:
            now = utc_now_iso()
            affected_nodes: set[str] = set()
            for alert in self.alerts:
                if alert["state"] != "resolved" and (alert_id is None or alert["id"] == alert_id):
                    alert["state"] = "resolved"
                    alert["resolved_at"] = now
                    if not alert["acknowledged_at"]:
                        alert["acknowledged_at"] = now
                    affected_nodes.add(alert["node_id"])
                    changed += 1
                    self._log_event_locked("ok", alert["node_id"], f"{alert['id']} resolved; node returning to normal")
            for nid in affected_nodes:
                still_open = any(a["node_id"] == nid and a["state"] != "resolved" for a in self.alerts)
                node = self._find_node_locked(nid)
                if node and not still_open:
                    node["status"] = "normal"
                    node["smoke_pct"] = 1.2
                    node["gas_ppm"] = 24
                    if node["temp_c"] > 40:
                        node["temp_c"] = 26.0
            if not any(a["state"] == "active" and a["severity"] == "critical" for a in self.alerts):
                self.siren_active = False
                if self.broadcast_state == "evacuate":
                    self.broadcast_state = "idle"
        if changed:
            self.publish()
        return changed

    def toggle_node_online(self, node_id: str, online: bool | None = None) -> dict[str, Any]:
        with self.lock:
            node = self._find_node_locked(node_id)
            if not node:
                raise KeyError(f"Node not found: {node_id}")
            if node["role"] == "coordinator":
                raise ValueError("Coordinator cannot be taken offline in this view")
            new_state = (not node["online"]) if online is None else bool(online)
            node["online"] = new_state
            node["last_seen"] = utc_now_iso()
            self._recompute_routes_locked()
            self._log_event_locked(
                "ok" if new_state else "warning",
                node["id"],
                f"{node['id']} ({node['name']}) came online" if new_state else f"{node['id']} ({node['name']}) went offline — rerouting mesh",
            )
            result = dict(node)
        self.publish()
        return result

    def add_node(self, payload: dict[str, Any]) -> dict[str, Any]:
        with self.lock:
            role = payload.get("role", "end_device")
            if role not in ("router", "end_device"):
                role = "end_device"
            prefix = "RTR" if role == "router" else "END"
            existing_nums = [
                int(n["id"].split("-")[1])
                for n in self.nodes
                if n["id"].startswith(prefix + "-") and n["id"].split("-")[1].isdigit()
            ]
            next_num = (max(existing_nums) + 1) if existing_nums else (1 if role == "router" else 101)
            node_id = f"{prefix}-{next_num:02d}" if role == "router" else f"{prefix}-{next_num}"
            x = max(10, min(90, int(payload.get("x", random.randint(15, 85)))))
            y = max(12, min(90, int(payload.get("y", random.randint(15, 88)))))
            node = {
                "id": node_id,
                "name": (payload.get("name") or f"New {role.replace('_', ' ').title()}").strip()[:40],
                "role": role,
                "zone": (payload.get("zone") or "Zone B").strip()[:32],
                "x": x,
                "y": y,
                "online": True,
                "battery": 100,
                "powered": role == "router",
                "rssi": -56 if role == "router" else -65,
                "lqi": 198 if role == "router" else 172,
                "temp_c": 25.0,
                "gas_ppm": 20,
                "smoke_pct": 1.0,
                "parent": None,
                "status": "normal",
                "last_seen": utc_now_iso(),
                "ieee": f"00:12:4B:00:29:A1:{random.randint(16, 255):02X}:{next_num % 256:02X}",
                "model": "ESP32-C6 Router" if role == "router" else "ESP32-H2 Sensor",
                "packets": 0,
            }
            self.nodes.append(node)
            self._recompute_routes_locked()
            self._log_event_locked("ok", node_id, f"Joined mesh: {node['name']} in {node['zone']} via {node['parent']}")
            result = dict(node)
        self.publish()
        return result

    def ingest_telemetry(self, payload: dict[str, Any]) -> dict[str, Any]:
        node_id = str(payload.get("node_id") or "").strip()
        if not node_id:
            raise ValueError("Missing required field: node_id")
        with self.lock:
            node = self._find_node_locked(node_id)
            if not node:
                node = {
                    "id": node_id,
                    "name": str(payload.get("name") or node_id),
                    "role": "end_device",
                    "zone": str(payload.get("zone") or "Field"),
                    "x": random.randint(16, 84),
                    "y": random.randint(16, 84),
                    "online": True,
                    "battery": 100,
                    "powered": False,
                    "rssi": -62,
                    "lqi": 180,
                    "temp_c": 25.0,
                    "gas_ppm": 20,
                    "smoke_pct": 1.0,
                    "parent": None,
                    "status": "normal",
                    "last_seen": utc_now_iso(),
                    "ieee": str(payload.get("ieee") or "00:12:4B:FF:FE:00:00:01"),
                    "model": str(payload.get("model") or "ESP32 Hardware Node"),
                    "packets": 0,
                }
                self.nodes.append(node)
                self._recompute_routes_locked()

            node["online"] = True
            node["last_seen"] = utc_now_iso()
            node["packets"] += 1
            self.total_packets += 1
            for field in ("battery", "rssi", "lqi", "temp_c", "gas_ppm", "smoke_pct"):
                if field in payload and payload[field] is not None:
                    node[field] = payload[field]
            self._log_event_locked("telemetry", node_id, f"Hardware telemetry received from {node_id}")
            emergency_type = payload.get("emergency")
            detail = str(payload.get("detail") or "")
        if emergency_type:
            self.trigger_emergency(node_id, str(emergency_type), detail=detail)
        else:
            self.publish()
        return {"ok": True, "node_id": node_id}

    def broadcast(self, command: str) -> dict[str, Any]:
        allowed = {
            "siren_test": ("Siren & strobe test sent to all routers", "warning", True),
            "evacuate": ("EVACUATE broadcast transmitted across Zigbee mesh", "critical", True),
            "all_clear": ("All-clear broadcast sent; sirens silenced", "ok", False),
            "silence": ("Siren silenced by operator", "info", False),
        }
        if command not in allowed:
            raise ValueError(f"Unknown broadcast command: {command}")
        msg, level, siren = allowed[command]
        with self.lock:
            self.siren_active = siren
            self.broadcast_state = "idle" if command in ("all_clear", "silence") else command
            self.total_packets += sum(1 for n in self.nodes if n["online"])
            self._log_event_locked(level, "COORD-00", msg)
        self.publish()
        return {"ok": True, "command": command, "siren_active": siren}

    def set_sim(self, running: bool) -> None:
        with self.lock:
            self.sim_running = bool(running)
            self._log_event_locked("info", "COORD-00", "Simulation resumed" if self.sim_running else "Simulation paused")
        self.publish()


STATE = ZigbeeMeshState()


def sim_loop(stop_event: threading.Event) -> None:
    while not stop_event.wait(2.5):
        try:
            STATE.tick()
        except Exception as exc:
            print(f"[sim] error: {exc}", file=sys.stderr)


MIME_TYPES = {
    ".html": "text/html; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".js": "application/javascript; charset=utf-8",
    ".json": "application/json; charset=utf-8",
    ".svg": "image/svg+xml",
    ".png": "image/png",
    ".ico": "image/x-icon",
}


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt: str, *args: Any) -> None:
        if "/api/events" in (fmt % args):
            return
        print(f"[{datetime.now().strftime('%H:%M:%S')}] {fmt % args}")

    def _send_json(self, data: Any, status: int = 200) -> None:
        body = json.dumps(data).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _read_json(self) -> dict[str, Any]:
        length = int(self.headers.get("Content-Length") or "0")
        if length == 0:
            return {}
        raw = self.rfile.read(min(length, 1024 * 1024))
        return json.loads(raw.decode("utf-8"))

    def _serve_static(self, rel_path: str) -> None:
        target = (STATIC_DIR / rel_path).resolve()
        if not str(target).startswith(str(STATIC_DIR.resolve())) or not target.is_file():
            self._send_json({"error": "Not found"}, status=404)
            return
        content = target.read_bytes()
        ctype = MIME_TYPES.get(target.suffix.lower(), "application/octet-stream")
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(content)))
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        self.wfile.write(content)

    def _handle_sse(self) -> None:
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Connection", "keep-alive")
        self.send_header("X-Accel-Buffering", "no")
        self.end_headers()

        q = STATE.subscribe()
        try:
            initial = json.dumps(STATE.snapshot(), separators=(",", ":"))
            self.wfile.write(f"data: {initial}\n\n".encode("utf-8"))
            self.wfile.flush()
            while True:
                try:
                    msg = q.get(timeout=15)
                    self.wfile.write(f"data: {msg}\n\n".encode("utf-8"))
                    self.wfile.flush()
                except queue.Empty:
                    self.wfile.write(b": keepalive\n\n")
                    self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, OSError):
            pass
        finally:
            STATE.unsubscribe(q)

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path
        if path == "/api/health":
            self._send_json({"ok": True, "service": "zigbee-emergency-system"})
            return
        if path == "/api/state":
            self._send_json(STATE.snapshot())
            return
        if path == "/api/events":
            self._handle_sse()
            return
        if path in ("/", "/index.html"):
            self._serve_static("index.html")
            return
        self._serve_static(path.lstrip("/"))

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path
        try:
            body = self._read_json()
            if path == "/api/trigger":
                node_id = str(body.get("node_id") or "").strip()
                alert_type = str(body.get("type") or "sos").strip()
                detail = str(body.get("detail") or "").strip()
                alert = STATE.trigger_emergency(node_id, alert_type, detail)
                self._send_json({"ok": True, "alert": alert}, status=HTTPStatus.CREATED)
                return
            if path == "/api/acknowledge":
                alert_id = body.get("alert_id")
                count = STATE.acknowledge_alert(str(alert_id) if alert_id else None)
                self._send_json({"ok": True, "acknowledged": count})
                return
            if path == "/api/resolve":
                alert_id = body.get("alert_id")
                count = STATE.resolve_alert(str(alert_id) if alert_id else None)
                self._send_json({"ok": True, "resolved": count})
                return
            if path == "/api/nodes":
                node = STATE.add_node(body)
                self._send_json({"ok": True, "node": node}, status=HTTPStatus.CREATED)
                return
            if path == "/api/nodes/toggle":
                node_id = str(body.get("node_id") or "").strip()
                online = body.get("online")
                node = STATE.toggle_node_online(node_id, online)
                self._send_json({"ok": True, "node": node})
                return
            if path == "/api/telemetry":
                result = STATE.ingest_telemetry(body)
                self._send_json(result)
                return
            if path == "/api/broadcast":
                cmd = str(body.get("command") or "").strip()
                self._send_json(STATE.broadcast(cmd))
                return
            if path == "/api/sim":
                if body.get("reset"):
                    STATE.reset(notify=True)
                elif "running" in body:
                    STATE.set_sim(bool(body["running"]))
                self._send_json({"ok": True, "sim_running": STATE.sim_running})
                return
            self._send_json({"error": "Endpoint not found"}, status=404)
        except KeyError as exc:
            self._send_json({"error": str(exc)}, status=404)
        except (ValueError, json.JSONDecodeError) as exc:
            self._send_json({"error": str(exc)}, status=400)


def main() -> None:
    port = DEFAULT_PORT
    host = DEFAULT_HOST
    if len(sys.argv) > 1 and sys.argv[1].isdigit():
        port = int(sys.argv[1])

    stop_event = threading.Event()
    sim_thread = threading.Thread(target=sim_loop, args=(stop_event,), daemon=True)
    sim_thread.start()

    server = ThreadingHTTPServer((host, port), Handler)
    server.daemon_threads = True

    def _shutdown(_sig: int, _frame: Any) -> None:
        stop_event.set()
        threading.Thread(target=server.shutdown, daemon=True).start()

    signal.signal(signal.SIGINT, _shutdown)
    signal.signal(signal.SIGTERM, _shutdown)

    print(f"Zigbee Emergency System running at http://{host}:{port}")
    try:
        server.serve_forever()
    finally:
        stop_event.set()
        server.server_close()


if __name__ == "__main__":
    main()
