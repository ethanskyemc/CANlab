// Circuit Canyon VehicleLab | SimulationApi.h | 0.3.0
// Added versioned simulation configuration and compact live telemetry.
#pragma once
#include <ArduinoJson.h>
#include "../can/CanService.h"

namespace vl {
void writeSimulation(JsonObject output, const Snapshot& snap);
void writeSimulationSchema(JsonDocument& output);
bool readSimulation(JsonObjectConst input, SimulationPatch& patch);
}
