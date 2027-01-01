#pragma once
#include "SimulationApi.h"
#include <cstring>
#include <cmath>
namespace vl {
template<typename T>
auto vehicleValue(T value) {
    if constexpr (std::is_enum_v<T>) return static_cast<uint8_t>(value);
    else return value;
}

void vehicleJson(JsonObject obj, const VehicleState& state, bool baseOnly = false) {
#define VL_WRITE(type, name, initial, minimum, maximum) \
    obj[#name] = vehicleValue(state.name);
    if (baseOnly) { VL_BASE_FIELDS(VL_WRITE) }
    else { VL_VEHICLE_FIELDS(VL_WRITE) }
#undef VL_WRITE
}

template<typename T>
bool readField(JsonVariantConst value, T& field, double low, double high) {
    if constexpr (std::is_same_v<T, bool>) {
        if (!value.is<bool>()) return false;
        field = value.as<bool>();
    } else {
        if (!value.is<double>() || value.is<bool>()) return false;
        const double number = value.as<double>();
        if (!std::isfinite(number) || number < low || number > high) return false;
        if constexpr (std::is_enum_v<T> || std::is_integral_v<T>) {
            if (std::floor(number) != number) return false;
        }
        field = static_cast<T>(number);
    }
    return true;
}

bool vehiclePatch(JsonObjectConst patch, VehiclePatch& command) {
    if (patch.isNull() || patch.size() == 0) return false;
    for (const auto& pair : patch) {
        const char* key = pair.key().c_str();
        const auto value = pair.value();
#define VL_READ(type, name, initial, minimum, maximum) \
        if (std::strcmp(key, #name) == 0) { \
            if (!readField(value, command.values.name, minimum, maximum)) return false; \
            command.fields.set(static_cast<size_t>(VehicleField::name)); \
            continue; \
        }
        VL_VEHICLE_FIELDS(VL_READ)
#undef VL_READ
        return false;
    }
    return true;
}

}
