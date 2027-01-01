// Circuit Canyon VehicleLab | SimulationApi.cpp | 0.3.0
// Added validated simulation, override and virtual ECU controls for web clients.
#include "SimulationApi.h"
#include <cstring>
#include <type_traits>

namespace vl {
namespace {
struct FieldDefinition {
    const char* key;
    const char* group;
    const char* type;
    double low, high;
};

template<typename T>
constexpr const char* fieldType() {
    if constexpr (std::is_same_v<T, bool>) return "boolean";
    if constexpr (std::is_integral_v<T> || std::is_enum_v<T>) return "integer";
    return "number";
}

constexpr FieldDefinition fields[] = {
#define VL_DEF(group, type, name, initial, minimum, maximum) {#name, group, fieldType<type>(), minimum, maximum},
#define VL_BASE(...) VL_DEF("base", __VA_ARGS__)
#define VL_ELECTRICAL(...) VL_DEF("electrical", __VA_ARGS__)
#define VL_POWERTRAIN(...) VL_DEF("powertrain", __VA_ARGS__)
#define VL_CHASSIS(...) VL_DEF("chassis", __VA_ARGS__)
#define VL_LIGHTING(...) VL_DEF("lighting", __VA_ARGS__)
#define VL_BODY(...) VL_DEF("body", __VA_ARGS__)
#define VL_CLIMATE(...) VL_DEF("climate", __VA_ARGS__)
    VL_BASE_FIELDS(VL_BASE)
    VL_ELECTRICAL_FIELDS(VL_ELECTRICAL)
    VL_POWERTRAIN_FIELDS(VL_POWERTRAIN)
    VL_CHASSIS_FIELDS(VL_CHASSIS)
    VL_LIGHTING_FIELDS(VL_LIGHTING)
    VL_BODY_FIELDS(VL_BODY)
    VL_CLIMATE_FIELDS(VL_CLIMATE)
#undef VL_DEF
#undef VL_BASE
#undef VL_ELECTRICAL
#undef VL_POWERTRAIN
#undef VL_CHASSIS
#undef VL_LIGHTING
#undef VL_BODY
#undef VL_CLIMATE
};
static_assert(std::size(fields) == fieldCount);

template<typename T>
auto wire(T value) {
    if constexpr (std::is_enum_v<T>) return static_cast<uint8_t>(value);
    else return value;
}

bool parseModule(const char* id, Module& module) {
    for (size_t i = 0; i < std::size(modules); ++i) {
        if (std::strcmp(id, modules[i].id)) continue;
        module = static_cast<Module>(i);
        return true;
    }
    return false;
}
}

void writeSimulationSchema(JsonDocument& output) {
    output["version"] = 1;
    auto schema = output["fields"].to<JsonArray>();
    for (size_t i = 0; i < fieldCount; ++i) {
        const auto& field = fields[i];
        auto row = schema.add<JsonArray>();
        row.add(field.key);
        row.add(field.group);
        row.add(field.type);
        row.add(field.low);
        row.add(field.high);
        row.add(VehicleModel::automatic(static_cast<VehicleField>(i)));
    }
    auto ecus = output["modules"].to<JsonArray>();
    for (size_t i = 0; i < std::size(modules); ++i) {
        const auto& module = modules[i];
        auto row = ecus.add<JsonObject>();
        row["id"] = module.id;
        row["name"] = module.name;
        row["channel"] = module.channel;
        unsigned count = 0;
        for (const auto& message : generic::messages) if (moduleIndex(message.module) == i) ++count;
        row["messages"] = count;
        if (i == moduleIndex(Module::ECM)) {
            row["request"] = generic::ecmRequestId;
            row["response"] = generic::ecmResponseId;
        } else if (i == moduleIndex(Module::TCM)) {
            row["request"] = generic::tcmRequestId;
            row["response"] = generic::tcmResponseId;
        }
    }
}

void writeSimulation(JsonObject output, const Snapshot& snap) {
    output["mode"] = snap.simulation.mode == SimulationMode::Dynamic ? "dynamic" : "manual";
    output["sleep_delay_s"] = snap.simulation.sleepDelayS;
    auto ecuStatus = output["modules"].to<JsonArray>();
    for (size_t i = 0; i < std::size(modules); ++i) {
        auto row = ecuStatus.add<JsonArray>();
        row.add(snap.simulation.modules[i].enabled);
        row.add(snap.moduleOnline[i]);
        row.add(snap.simulation.modules[i].periodMultiplier);
        row.add(modules[i].powertrain ? snap.vehicle.powertrain_awake : snap.vehicle.vehicle_awake);
    }
    auto overrides = output["overrides"].to<JsonArray>();
    for (size_t i = 0; i < fieldCount; ++i) if (snap.overrides.test(i)) overrides.add(i);
    auto effective = output["values"].to<JsonArray>();
    auto overridden = output["overridden_values"].to<JsonArray>();
#define VL_PACK(type, name, initial, minimum, maximum) \
    effective.add(wire(snap.vehicle.name)); \
    if (snap.overrides.test(static_cast<size_t>(VehicleField::name))) overridden.add(wire(snap.manual.name));
    VL_VEHICLE_FIELDS(VL_PACK)
#undef VL_PACK
}

bool readSimulation(JsonObjectConst input, SimulationPatch& patch) {
    if (!input.size()) return false;
    if (input["module"].is<const char*>()) {
        if (!parseModule(input["module"].as<const char*>(), patch.module)) return false;
        auto& settings = patch.values.modules[moduleIndex(patch.module)];
        patch.setEnabled = input["enabled"].is<bool>();
        patch.setRate = input["period_multiplier"].is<uint8_t>();
        if ((!patch.setEnabled && !patch.setRate) ||
            input.size() != 1U + patch.setEnabled + patch.setRate) return false;
        if (patch.setEnabled) settings.enabled = input["enabled"].as<bool>();
        if (patch.setRate) {
            settings.periodMultiplier = input["period_multiplier"].as<uint8_t>();
            if (settings.periodMultiplier < 1 || settings.periodMultiplier > 8) return false;
        }
        return true;
    }
    for (const auto& pair : input) {
        const char* key = pair.key().c_str();
        const auto value = pair.value();
        if (!std::strcmp(key, "mode") && value.is<const char*>()) {
            const auto mode = value.as<const char*>();
            if (std::strcmp(mode, "manual") && std::strcmp(mode, "dynamic")) return false;
            patch.values.mode = !std::strcmp(mode, "dynamic") ? SimulationMode::Dynamic : SimulationMode::Manual;
            patch.setMode = true;
        } else if (!std::strcmp(key, "sleep_delay_s") && value.is<uint16_t>() && value.as<uint16_t>() <= 600) {
            patch.values.sleepDelayS = value.as<uint16_t>();
            patch.setDelay = true;
        } else if (!std::strcmp(key, "automatic") && value.is<const char*>()) {
            const char* name = value.as<const char*>();
            if (!std::strcmp(name, "all")) patch.clearAll = true;
            else {
                bool found = false;
                for (size_t i = 0; i < fieldCount; ++i) {
                    if (std::strcmp(name, fields[i].key) || !VehicleModel::automatic(static_cast<VehicleField>(i))) continue;
                    patch.clearOverrides.set(i);
                    found = true;
                    break;
                }
                if (!found) return false;
            }
        } else return false;
    }
    return true;
}
}
