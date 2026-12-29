/*
 * Zigbee Emergency System - ESP32-C6 Coordinator Reference Firmware
 * ------------------------------------------------------------------
 * Bridges Zigbee/mesh emergency packets from ESP32-H2/C6 end devices
 * to USB Serial as JSON lines for firmware/serial_bridge.py.
 *
 * Replace the sample packet builder with your ESP-IDF / Arduino Zigbee
 * ZCL callback when flashing physical ESP32-C6 hardware.
 */

#include <Arduino.h>

static const uint32_t SERIAL_BAUD = 115200;
static const uint32_t HEARTBEAT_MS = 5000;
static uint32_t lastHeartbeat = 0;

void emitJson(const char* nodeId, const char* emergency, int rssi, int lqi, int battery, float tempC, int gasPpm, float smokePct, const char* detail) {
  Serial.print("{\"node_id\":\"");
  Serial.print(nodeId);
  Serial.print("\",\"rssi\":");
  Serial.print(rssi);
  Serial.print(",\"lqi\":");
  Serial.print(lqi);
  Serial.print(",\"battery\":");
  Serial.print(battery);
  Serial.print(",\"temp_c\":");
  Serial.print(tempC, 1);
  Serial.print(",\"gas_ppm\":");
  Serial.print(gasPpm);
  Serial.print(",\"smoke_pct\":");
  Serial.print(smokePct, 1);
  if (emergency && emergency[0] != '\0') {
    Serial.print(",\"emergency\":\"");
    Serial.print(emergency);
    Serial.print("\",\"detail\":\"");
    Serial.print(detail);
    Serial.print("\"");
  }
  Serial.println("}");
}

void setup() {
  Serial.begin(SERIAL_BAUD);
  delay(300);
  Serial.println("{\"node_id\":\"COORD-00\",\"rssi\":-32,\"lqi\":255,\"battery\":100}");
}

void loop() {
  if (millis() - lastHeartbeat >= HEARTBEAT_MS) {
    lastHeartbeat = millis();
    emitJson("COORD-00", "", -32, 255, 100, 31.0, 18, 1.0, "");
  }

  // Example manual trigger over serial: send 'E' to emit a test SOS frame
  if (Serial.available() > 0) {
    char cmd = Serial.read();
    if (cmd == 'E') {
      emitJson("END-102", "sos", -61, 184, 88, 24.1, 20, 1.0, "Hardware test SOS button pressed");
    }
  }
}
