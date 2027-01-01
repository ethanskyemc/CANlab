// CANlab | Desktop bridge for VehicleLab 0.3.0 / Generic ICE 1.1.0
#include "simulation/VehicleModel.h"
#include "can/MessageScheduler.h"

using namespace vl;

struct Session {
    VehicleModel model;
    MessageScheduler scheduler;
    uint8_t channel;
};

static_assert(sizeof(Frame) == 32 && offsetof(Frame, data) == 14);
static_assert(sizeof(generic::messages) / sizeof(Message) == 29);

extern "C" {
Session* create_session(int channel, int dynamic) {
    auto* session = new Session{};
    session->channel = channel;
    SimulationPatch settings{};
    settings.setMode = true;
    settings.values.mode = dynamic ? SimulationMode::Dynamic : SimulationMode::Manual;
    session->model.configure(settings);
    session->scheduler.start(0);
    return session;
}

void destroy_session(Session* session) {
    delete session;
}

void update_inputs(Session* session, const double* inputs) {
    VehiclePatch patch{};
    auto& state = patch.values;
    state.ignition = static_cast<Ignition>(int(inputs[0]));
    state.key_present = state.ignition != Ignition::Off;
    state.transmission_range = static_cast<Range>(int(inputs[1]));
    state.accelerator_pct = inputs[2];
    state.brake_pct = inputs[3];
    state.steering_deg = inputs[4];
    state.left_turn = inputs[5];
    state.right_turn = inputs[6];
    state.hazards = inputs[7];
    state.driver_door = inputs[8];
    state.light_switch = inputs[9] ? LightSwitch::On : LightSwitch::Off;
    state.horn = inputs[10];
    state.parking_brake = inputs[11];
    for (auto field : {VehicleField::ignition, VehicleField::key_present,
                       VehicleField::transmission_range, VehicleField::accelerator_pct,
                       VehicleField::brake_pct, VehicleField::steering_deg,
                       VehicleField::left_turn, VehicleField::right_turn,
                       VehicleField::hazards, VehicleField::driver_door,
                       VehicleField::light_switch, VehicleField::horn, VehicleField::parking_brake})
        patch.fields.set(static_cast<size_t>(field));
    if (session->model.settings().mode == SimulationMode::Manual) {
        state.gear = static_cast<Gear>(int(inputs[1]));
        state.speed_kmh = inputs[12];
        state.rpm = inputs[13];
        state.fuel_pct = inputs[14];
        state.low_beam = state.parking_lights = inputs[9];
        state.brake_lights = state.brake_switch = state.brake_pct > 2;
        state.reverse_lights = state.gear == Gear::Reverse;
        state.wheel_fl_kmh = state.wheel_fr_kmh = state.wheel_rl_kmh = state.wheel_rr_kmh = state.speed_kmh;
        patch.fields.set();
    }
    session->model.patch(patch);
}

int tick(Session* session, uint64_t now, Frame* output, double* readings) {
    auto& model = session->model;
    model.step(now, false);
    const auto& state = model.state();
    readings[0] = state.speed_kmh;
    readings[1] = state.rpm;
    readings[2] = state.fuel_pct;
    readings[3] = state.engine_running;
    readings[4] = state.cranking;
    int count = 0;
    session->scheduler.run(now, state, model.settings().modules, [&](Frame frame, Module owner) {
        if (frame.channel != session->channel || !model.awake(owner)) return false;
        output[count++] = frame;
        return true;
    });
    return count;
}
}
