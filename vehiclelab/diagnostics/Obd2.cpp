// Circuit Canyon VehicleLab | Obd2.cpp | 0.1.0
// 0.2.0 - Added PID sets for ECM, TCM and freeze-frame data.
#include "Obd2.h"
#include <cmath>

namespace vl {
namespace {
uint8_t percent(float value) {
    return std::lround(static_cast<double>(value) * 255 / 100);
}

void bigEndian16(uint8_t* bytes, uint16_t value) {
    bytes[0] = value >> 8;
    bytes[1] = value & 0xff;
}

using Encoder = uint8_t (*)(const VehicleState&, uint8_t*);
struct Pid { uint8_t id; Encoder encode; };

constexpr Pid pids[] = {
    {0x01, [](const VehicleState& s, uint8_t* b) -> uint8_t {
        b[0] = s.mil ? 0x80 : 0;
        return 4; // Zero DTC count, no modeled readiness monitors.
    }},
    {0x04, [](const VehicleState& s, uint8_t* b) -> uint8_t {
        b[0] = percent(s.engine_load_pct); return 1;
    }},
    {0x05, [](const VehicleState& s, uint8_t* b) -> uint8_t {
        b[0] = std::lround(s.coolant_c + 40); return 1;
    }},
    {0x0c, [](const VehicleState& s, uint8_t* b) -> uint8_t {
        bigEndian16(b, std::lround(s.rpm * 4)); return 2;
    }},
    {0x0d, [](const VehicleState& s, uint8_t* b) -> uint8_t {
        b[0] = std::lround(s.speed_kmh); return 1;
    }},
    {0x11, [](const VehicleState& s, uint8_t* b) -> uint8_t {
        b[0] = percent(s.throttle_pct); return 1;
    }},
    {0x2f, [](const VehicleState& s, uint8_t* b) -> uint8_t {
        b[0] = percent(s.fuel_pct); return 1;
    }},
    {0x42, [](const VehicleState& s, uint8_t* b) -> uint8_t {
        bigEndian16(b, std::lround(s.battery_v * 1000)); return 2;
    }},
    {0x49, [](const VehicleState& s, uint8_t* b) -> uint8_t {
        b[0] = percent(s.accelerator_pct); return 1;
    }},
    {0x06, [](const VehicleState& s, uint8_t* b) -> uint8_t {
        b[0] = std::lround((s.stft_b1_pct + 100) * 1.28); return 1;
    }},
    {0x07, [](const VehicleState& s, uint8_t* b) -> uint8_t {
        b[0] = std::lround((s.ltft_b1_pct + 100) * 1.28); return 1;
    }},
    {0x0a, [](const VehicleState& s, uint8_t* b) -> uint8_t {
        b[0] = std::lround(s.fuel_pressure_kpa / 3); return 1;
    }},
    {0x0b, [](const VehicleState& s, uint8_t* b) -> uint8_t {
        b[0] = std::lround(s.map_kpa); return 1;
    }},
    {0x0e, [](const VehicleState& s, uint8_t* b) -> uint8_t {
        b[0] = std::lround((s.timing_deg + 64) * 2); return 1;
    }},
    {0x0f, [](const VehicleState& s, uint8_t* b) -> uint8_t {
        b[0] = std::lround(s.intake_c + 40); return 1;
    }},
    {0x10, [](const VehicleState& s, uint8_t* b) -> uint8_t {
        bigEndian16(b, std::lround(s.maf_g_s * 100)); return 2;
    }},
    {0x13, [](const VehicleState&, uint8_t* b) -> uint8_t {
        b[0] = 0x03; return 1; // Single bank, two oxygen sensors.
    }},
    {0x14, [](const VehicleState& s, uint8_t* b) -> uint8_t {
        b[0] = std::lround(s.oxygen_b1s1_v * 200);
        b[1] = std::lround((s.stft_b1_pct + 100) * 1.28);
        return 2;
    }},
    {0x15, [](const VehicleState& s, uint8_t* b) -> uint8_t {
        b[0] = std::lround(s.oxygen_b1s2_v * 200);
        b[1] = 0xff; // Downstream sensor does not calculate short-term fuel trim.
        return 2;
    }},
    {0x1f, [](const VehicleState& s, uint8_t* b) -> uint8_t {
        bigEndian16(b, std::lround(s.engine_runtime_s)); return 2;
    }},
    {0x21, [](const VehicleState& s, uint8_t* b) -> uint8_t {
        bigEndian16(b, std::lround(s.distance_with_mil_km)); return 2;
    }},
    {0x31, [](const VehicleState& s, uint8_t* b) -> uint8_t {
        bigEndian16(b, std::lround(s.distance_since_clear_km)); return 2;
    }},
    {0x33, [](const VehicleState& s, uint8_t* b) -> uint8_t {
        b[0] = std::lround(s.barometric_kpa); return 1;
    }},
    {0x3c, [](const VehicleState& s, uint8_t* b) -> uint8_t {
        bigEndian16(b, std::lround((s.catalyst_b1s1_c + 40) * 10)); return 2;
    }},
    {0x3e, [](const VehicleState& s, uint8_t* b) -> uint8_t {
        bigEndian16(b, std::lround((s.catalyst_b1s2_c + 40) * 10)); return 2;
    }},
    {0x43, [](const VehicleState& s, uint8_t* b) -> uint8_t {
        bigEndian16(b, std::lround(s.absolute_load_pct * 255 / 100)); return 2;
    }},
    {0x46, [](const VehicleState& s, uint8_t* b) -> uint8_t {
        b[0] = std::lround(s.ambient_c + 40); return 1;
    }},
    {0x52, [](const VehicleState& s, uint8_t* b) -> uint8_t {
        b[0] = std::lround(s.ethanol_pct * 255 / 100); return 1;
    }},
    {0x5e, [](const VehicleState& s, uint8_t* b) -> uint8_t {
        bigEndian16(b, std::lround(s.fuel_rate_lph * 20)); return 2;
    }},
    {0x5c, [](const VehicleState& s, uint8_t* b) -> uint8_t {
        b[0] = std::lround(s.oil_temp_c + 40); return 1;
    }}
};

bool inSet(uint8_t id, PidSet set) {
    switch (set) {
        case PidSet::Current: return true;
        case PidSet::Freeze: return id != 1;
        case PidSet::Transmission: return id == 0x0d || id == 0x42;
    }
    return false;
}
}

uint8_t encodeObdPid(uint8_t id, const VehicleState& state, uint8_t* bytes, PidSet set) {
    if ((id & 0x1f) == 0 && id <= 0x40) {
        for (const auto& pid : pids) {
            if (!inSet(pid.id, set)) continue;
            const int bit = pid.id - id;
            if (bit > 0 && bit <= 32) bytes[(bit - 1) / 8] |= 0x80U >> ((bit - 1) % 8);
            if (bit > 32) bytes[3] |= 1;
        }
        if (set == PidSet::Freeze && id == 0) bytes[0] |= 0x40; // Cause DTC, PID 02.
        return 4;
    }
    for (const auto& pid : pids) {
        if (pid.id == id && inSet(id, set)) return pid.encode(state, bytes);
    }
    return 0;
}

}
