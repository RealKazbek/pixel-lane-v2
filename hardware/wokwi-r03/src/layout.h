#pragma once
#define N_A 168
#define N_B 168
#define N_C 168
#define PL_MAP "3280289c7bdb"
struct Zone {const char *id; uint8_t branch; uint16_t start,len;};
static const Zone z[] = {{"ABW-01",2,2,48},
{"ABE-01",2,50,48},
{"SAW-01",1,42,86},
{"SAE-01",0,0,86},
{"GAS-01",2,98,24},
{"GAS-03",1,128,40},
{"GAN-01",0,86,48},
{"GAN-03",0,134,24},
{"ROS-01",2,122,2},
{"ROS-03",1,0,40},
{"RON-01",1,40,2},
{"RON-02",2,124,40},
{"KUW-01",0,158,2},
{"KUE-01",0,160,2},
{"MYW-01",0,162,2},
{"MYE-01",2,0,2},
{"EGS-01",2,164,4},
{"EGN-01",0,164,4}};
struct Mask {uint8_t branch; uint16_t start,len;};
static const Mask masks[] = {{2,44,4},
{2,6,2},
{2,52,6},
{2,92,4},
{1,82,4},
{1,44,4},
{0,42,4},
{0,80,4},
{1,146,4},
{0,152,4}};
