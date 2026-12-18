#include "wokwi-api.h"

#define WIDTH 24
#define HEIGHT 61
static pin_t common, lamps[3];
static buffer_t display;
static uint32_t pixels[WIDTH * HEIGHT];

static void draw(void *data, pin_t pin, uint32_t value) {
  (void)data;
  (void)pin;
  (void)value;
  const uint32_t bright[] = {0xff4d4dff, 0xff38c7ff, 0xff69df32};
  const uint32_t dark[] = {0xff303073, 0xff304871, 0xff36552a};
  uint32_t colors[3];
  for (unsigned i = 0; i < 3; ++i) {
    colors[i] = pin_read(common) && !pin_read(lamps[i]) ? bright[i] : dark[i];
  }
  for (int y = 0; y < HEIGHT; ++y) {
    for (int x = 0; x < WIDTH; ++x) {
      uint32_t color = 0xff25211c;
      for (int n = 0; n < 3; ++n) {
        int dx = x - 12, dy = y - (11 + 19 * n);
        if (dx * dx + dy * dy <= 49) color = colors[n];
      }
      pixels[y * WIDTH + x] = color;
    }
  }
  buffer_write(display, 0, (uint8_t *)pixels, sizeof pixels);
}

void chip_init(void) {
  uint32_t width, height;
  display = framebuffer_init(&width, &height);
  common = pin_init("COM", INPUT);
  lamps[0] = pin_init("R", INPUT_PULLUP);
  lamps[1] = pin_init("Y", INPUT_PULLUP);
  lamps[2] = pin_init("G", INPUT_PULLUP);
  const pin_watch_config_t watch = {.edge = BOTH, .pin_change = draw};
  pin_watch(common, &watch);
  for (unsigned i = 0; i < 3; ++i) pin_watch(lamps[i], &watch);
  draw(0, 0, 0);
}
