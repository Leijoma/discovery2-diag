// AUTO-GENERATED from src/d2diag/signals/slabs.json by tools/gen_signal_header.py.
// DO NOT EDIT. Regenerate: python3 tools/gen_signal_header.py
// Decode table for the node's SLABS view (web page). Requires Kind/Field from kline_core.h.

static const Field SLABS_FIELDS[] = {
  { "height_left", 0x54,  0, U8   ,          1.0f,       0.0f },
  { "height_right", 0x54,  1, U8   ,          1.0f,       0.0f },
  { "abs_sensor_fr", 0x50,  0, U8   ,         0.02f,       0.0f },
  { "abs_sensor_fl", 0x50,  2, U8   ,         0.02f,       0.0f },
  { "abs_sensor_rr", 0x50,  3, U8   ,         0.02f,       0.0f },
  { "abs_sensor_rl", 0x50,  1, U8   ,         0.02f,       0.0f },
  { "wheel_speed_fr", 0x43,  0, U16LE,          1.0f,       0.0f },
  { "wheel_speed_fl", 0x43,  2, U16LE,          1.0f,       0.0f },
  { "wheel_speed_rr", 0x43,  4, U16LE,          1.0f,       0.0f },
  { "wheel_speed_rl", 0x43,  6, U16LE,          1.0f,       0.0f },
};
static const size_t NSLABS_FIELDS = sizeof SLABS_FIELDS / sizeof SLABS_FIELDS[0];
