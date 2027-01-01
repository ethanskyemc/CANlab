// CANlab | VehicleLab desktop host. The adapter owns I/O, the model owns time and state.
#include "web/VehicleApi.h"
#include "web/DiagnosticApi.h"
#include <string>

using namespace vl;

struct Session {
    VehicleModel model;
    MessageScheduler scheduler;
    Diagnostics diagnostics;
    uint8_t network = 0;
    uint64_t now = 0;
    uint64_t release = 0;
    Frame delayed{};
    std::string response;

    void step(uint64_t time) {
        now = time;
        model.step(now, diagnostics.effective(model.state(), now).mil);
        diagnostics.availability(model.awake(Module::ECM), model.awake(Module::TCM), now);
        if (diagnostics.takeEngineClear()) {
            model.clearManualMil();
            model.clearDiagnosticDistance();
        }
    }

    Snapshot snapshot() const {
        Snapshot snap{};
        snap.vehicle = diagnostics.effective(model.state(), now);
        snap.manual = model.manual();
        snap.simulation = model.settings();
        snap.overrides = model.overrides();
        snap.armed = network != 0;
        for (size_t i = 0; i < std::size(modules); ++i) {
            auto module = static_cast<Module>(i);
            snap.moduleOnline[i] = model.awake(module) && diagnostics.broadcastOnline(module);
        }
        return snap;
    }
};

static_assert(sizeof(Frame) == 32 && offsetof(Frame, data) == 14);
static_assert(std::size(generic::messages) == 29);

// DiagnosticApi reads the current session on the calling thread.
thread_local Session* current;
namespace vl {
DiagnosticStatus diagnosticStatus() { return current->diagnostics.status(); }
DiagnosticLog diagnosticLog() { return current->diagnostics.log(); }
}

extern "C" {
Session* create_session(int channel, int dynamic) {
    auto* session = new Session{};
    session->network = channel;
    SimulationPatch settings{};
    settings.setMode = true;
    settings.values.mode = dynamic ? SimulationMode::Dynamic : SimulationMode::Manual;
    session->model.configure(settings);
    session->step(0);
    return session;
}

void destroy_session(Session* session) { delete session; }

void arm(Session* session, int network, uint64_t now) {
    session->network = network;
    session->release = 0;
    session->diagnostics.resetTransport();
    session->scheduler = {};
    session->scheduler.start(now);
}

const char* command(Session* session, const char* path, const char* body) {
    current = session;
    JsonDocument input, output;
    if (deserializeJson(input, body, DeserializationOption::NestingLimit(5))) return nullptr;
    auto data = input.as<JsonObjectConst>();
    auto& model = session->model;
    if (!strcmp(path, "state")) {
        VehiclePatch patch{};
        if (!vehiclePatch(data, patch)) return nullptr;
        model.patch(patch);
    } else if (!strcmp(path, "simulation")) {
        SimulationPatch patch{};
        if (!readSimulation(data, patch)) return nullptr;
        model.configure(patch);
    } else if (!strcmp(path, "diagnostics")) {
        DiagCommand cmd{};
        if (data.size()) {
            if (!readDiagnosticCommand(data, cmd) ||
                (session->network && cmd.action == DiagAction::Options)) return nullptr;
            auto state = model.state();
            if (!session->diagnostics.command(cmd, state, session->now)) return nullptr;
            session->release = 0;
        }
    } else if (!strcmp(path, "simulation/schema")) {
        writeSimulationSchema(output);
    } else if (!strcmp(path, "diagnostics/log")) {
        writeDiagnosticLog(output);
    } else if (strcmp(path, "update")) return nullptr;

    session->step(session->now);
    const auto snap = session->snapshot();
    if (!strcmp(path, "diagnostics")) {
        writeDiagnostics(output, snap);
    } else if (!strcmp(path, "simulation")) {
        writeSimulation(output.to<JsonObject>(), snap);
    } else if (!strcmp(path, "state") || !strcmp(path, "update")) {
        vehicleJson(output["state"].to<JsonObject>(), snap.vehicle, true);
        vehicleJson(output["manual"].to<JsonObject>(), snap.manual, true);
        writeSimulation(output["simulation"].to<JsonObject>(), snap);
    }
    session->response.clear();
    serializeJson(output, session->response);
    return session->response.c_str();
}

void ingest(Session* session, uint32_t id, const uint8_t* data, int length) {
    if (session->network != 1 || length < 1 || length > 8) return;
    Frame frame{};
    frame.id = id;
    frame.channel = 1;
    frame.dlc = length;
    memcpy(frame.data, data, length);
    auto state = session->model.state();
    session->diagnostics.ingest(frame, state, session->now);
}

int tick(Session* session, uint64_t now, Frame* output, double* readings) {
    session->step(now);
    auto& model = session->model;
    auto& diagnostics = session->diagnostics;
    const auto state = diagnostics.effective(model.state(), now);
    readings[0] = state.speed_kmh;
    readings[1] = state.rpm;
    readings[2] = state.fuel_pct;
    readings[3] = state.engine_running;
    readings[4] = state.cranking;
    if (!session->network) return 0;
    int count = 0;
    Ecu ecu{};
    Frame reply{};
    if (session->network == 1 && diagnostics.next(now, reply, ecu)) {
        output[count++] = reply;
        diagnostics.submitted(ecu, reply);
    }
    session->scheduler.run(now, state, model.settings().modules, [&](Frame frame, Module owner) {
        uint64_t release = now;
        if (frame.channel != session->network || !model.awake(owner) ||
            !diagnostics.broadcastOnline(owner) || !diagnostics.shapeEngine(frame, release, now))
            return false;
        if (release != now) {
            if (session->release) return false;
            session->release = release;
            session->delayed = frame;
        } else output[count++] = frame;
        return true;
    });
    if (session->release && now >= session->release) {
        if (now - session->release <= 25000 && model.awake(Module::ECM) &&
            diagnostics.broadcastOnline(Module::ECM)) output[count++] = session->delayed;
        session->release = 0;
    }
    return count;
}

void submitted(Session* session, const Frame* frame, bool sent) {
    if (frame->id == generic::ecmResponseId || frame->id == generic::tcmResponseId) {
        auto ecu = frame->id == generic::ecmResponseId ? Ecu::ECM : Ecu::TCM;
        session->diagnostics.confirmed(ecu, *frame, sent, session->now);
    }
}
}
