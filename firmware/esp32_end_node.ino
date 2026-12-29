/*
 * Zigbee Emergency System - ESP32-H2 / ESP32-C6 End Node Reference Firmware
 * -------------------------------------------------------------------------
 * Monitors a physical SOS button, optional smoke/gas analog sensor (MQ-2),
 * and reports alerts to the Zigbee coordinator.
 */

#include <Arduino.h>

static const int PIN_SOS_BUTTON = 9;    // Active LOW push button
static const int PIN_GAS_SENSOR = 2;    // Analog pin (ADC)
static const int PIN_STATUS_LED = 8;    // Onboard status LED
static const int GAS_THRESHOLD  = 1800; // Adjust after sensor calibration

static bool lastButtonState = HIGH;
static uint32_t lastReportMs = 0;

void sendAlert(const char* type, int gasRaw) {
  digitalWrite(PIN_STATUS_LED, HIGH);
  Serial.print("{\"node_id\":\"END-103\",\"emergency\":\"");
  Serial.print(type);
  Serial.print("\",\"gas_ppm\":");
  Serial.print(map(gasRaw, 0, 4095, 15, 950));
  Serial.println(",\"detail\":\"Triggered by physical ESP32 sensor node\"}");
}

void setup() {
  Serial.begin(115200);
  pinMode(PIN_SOS_BUTTON, INPUT_PULLUP);
  pinMode(PIN_STATUS_LED, OUTPUT);
  digitalWrite(PIN_STATUS_LED, LOW);
}

void loop() {
  bool btn = digitalRead(PIN_SOS_BUTTON);
  int gasRaw = analogRead(PIN_GAS_SENSOR);

  if (lastButtonState == HIGH && btn == LOW) {
    delay(40); // debounce
    if (digitalRead(PIN_SOS_BUTTON) == LOW) {
      sendAlert("sos", gasRaw);
    }
  }
  lastButtonState = btn;

  if (gasRaw > GAS_THRESHOLD && (millis() - lastReportMs > 10000)) {
    lastReportMs = millis();
    sendAlert("gas", gasRaw);
  }

  delay(50);
}
