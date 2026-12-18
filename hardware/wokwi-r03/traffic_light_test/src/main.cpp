#include <Arduino.h>
#include "head_map.h"

static constexpr int PIN_SER = 23;
static constexpr int PIN_CLK = 18;
static constexpr int PIN_LAT = 19;
static constexpr int PIN_OE  = 21;
static constexpr uint64_t ALL_BITS = (UINT64_C(1) << 48) - 1;

static uint64_t bitsFor(const char *first, char firstColor,
                        const char *second = nullptr, char secondColor = 0) {
  uint64_t bits = ALL_BITS;
  for (const auto &c : HEAD_CHANNELS) {
    bool selected = (strcmp(c.id, first) == 0 && c.color == firstColor) ||
                    (second && strcmp(c.id, second) == 0 && c.color == secondColor);
    if (selected) bits &= ~(UINT64_C(1) << c.bit); // same active-low chain as main firmware
  }
  return bits;
}

static uint64_t bitsForAll(char color) {
  uint64_t bits = ALL_BITS;
  for (const auto &c : HEAD_CHANNELS) {
    if (c.color == color) bits &= ~(UINT64_C(1) << c.bit);
  }
  return bits;
}

static void write595(uint64_t bits) {
  digitalWrite(PIN_OE, LOW);
  for (int bit = 47; bit >= 0; --bit) {
    digitalWrite(PIN_SER, !((bits >> bit) & 1U));
    digitalWrite(PIN_CLK, LOW);
    delayMicroseconds(1);
    digitalWrite(PIN_CLK, HIGH);
  }
  digitalWrite(PIN_LAT, LOW);
  delayMicroseconds(1);
  digitalWrite(PIN_LAT, HIGH);
  digitalWrite(PIN_OE, HIGH);
}

static void allOff() { write595(ALL_BITS); }

static void showAll(char color, uint32_t dwell_ms) {
  Serial.printf("ALL 14 HEADS: %c ON\n", color);
  write595(bitsForAll(color));
  delay(dwell_ms);
}

void setup() {
  Serial.begin(115200);
  pinMode(PIN_OE, OUTPUT);
  pinMode(PIN_CLK, OUTPUT);
  pinMode(PIN_LAT, OUTPUT);
  pinMode(PIN_SER, OUTPUT);
  digitalWrite(PIN_CLK, HIGH);
  digitalWrite(PIN_LAT, HIGH);
  allOff();
  Serial.println("TRAFFIC_LIGHT_TEST START: ALL OFF");
  delay(1000);
}

void loop() {
  showAll('G', 3000);
  showAll('Y', 3000);
  showAll('R', 3000);
  allOff();
  Serial.println("ALL 14 HEADS: ALL OFF");
  delay(1000);
}

