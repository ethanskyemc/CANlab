// Circuit Canyon VehicleLab | MessageScheduler.h | 0.1.0
// Initial monotonic scheduler with per-message intervals and no catch-up bursts.
#pragma once
#include "GenericProfile.h"

namespace vl {
class MessageScheduler {
public:
    void start(uint64_t nowUs);
    template<typename Submit>
    void run(uint64_t nowUs, const VehicleState& state, const ModuleConfig& modules, Submit submit) {
        for (size_t i = 0; i < count; ++i) {
            auto& slot = slots_[i];
            const auto& message = generic::messages[i];
            const auto& module = modules[moduleIndex(message.module)];
            const uint64_t period = message.periodMs * 1000ULL * module.periodMultiplier;
            if (slot.multiplier != module.periodMultiplier) {
                slot.multiplier = module.periodMultiplier;
                const uint64_t phase = epochUs_ + message.phaseMs * 1000ULL;
                slot.dueUs = nowUs <= phase ? phase : phase + ((nowUs - phase + period - 1) / period) * period;
            }
            if (nowUs < slot.dueUs) continue;
            const uint64_t skipped = (nowUs - slot.dueUs) / period;
            slot.dueUs += (skipped + 1) * period;
            missed_[message.channel - 1] += skipped;
            if (module.enabled && submit(encode(message, state, slot.sequence), message.module)) ++slot.sequence;
        }
    }
    uint32_t missed(unsigned channelIndex) const { return missed_[channelIndex]; }

private:
    static constexpr size_t count = sizeof(generic::messages) / sizeof(Message);
    struct Slot { uint64_t dueUs; uint32_t sequence; uint8_t multiplier = 1; };
    Slot slots_[count]{};
    uint64_t epochUs_ = 0;
    uint32_t missed_[2]{};
};
}
