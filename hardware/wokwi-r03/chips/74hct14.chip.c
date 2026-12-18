#include "wokwi-api.h"

struct Gate { pin_t input, output; };
static struct Gate gates[6];
static pin_t vcc;

static void invert(void *data, pin_t pin, uint32_t value) {
  (void)pin;
  (void)value;
  const struct Gate *gate = data;
  pin_write(gate->output, pin_read(vcc) && !pin_read(gate->input));
}

static void power_changed(void *data, pin_t pin, uint32_t value) {
  (void)data;
  for (unsigned i = 0; i < 6; ++i) invert(&gates[i], pin, value);
}

void chip_init(void) {
  const char *inputs[] = {"1A", "2A", "3A", "4A", "5A", "6A"};
  const char *outputs[] = {"1Y", "2Y", "3Y", "4Y", "5Y", "6Y"};
  vcc = pin_init("VCC", INPUT);
  pin_init("GND", INPUT);
  const pin_watch_config_t power = {.edge = BOTH, .pin_change = power_changed};
  pin_watch(vcc, &power);
  for (unsigned i = 0; i < 6; ++i) {
    gates[i].input = pin_init(inputs[i], INPUT);
    gates[i].output = pin_init(outputs[i], OUTPUT_LOW);
    const pin_watch_config_t watch = {
      .user_data = &gates[i], .edge = BOTH, .pin_change = invert,
    };
    pin_watch(gates[i].input, &watch);
  }
  power_changed(0, 0, 0);
}
