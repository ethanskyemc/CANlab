# CANlab 0.4.1 | Track stable bits across all IDs, retaining short pulses.
import time

class Hunt:
    def __init__(self, phase='idle'):
        self.phase = phase
        self.start = time.monotonic()
        self.samples = {}
        self.hits = {}
        self.ignored = set()

    def observe(self, key, data):
        if self.phase == 'idle':
            return
        if self.phase == 'learn':
            if key not in self.samples:
                self.samples[key] = [data, 1, 0]
                return
            sample = self.samples[key]
            if len(sample[0]) != len(data):
                self.ignored.add(key)
                return
            sample[1] += 1
            if sample[0] != data:
                sample[2] |= int.from_bytes(sample[0],'little') ^ int.from_bytes(data,'little')
            return
        if key not in self.samples or key in self.ignored:
            return
        sample = self.samples[key]
        if len(data) != len(sample[0]):
            self.ignored.add(key)
            return
        if data == sample[0]:
            return
        before = int.from_bytes(sample[0],'little')
        mask = (before ^ int.from_bytes(data,'little')) & ~sample[2]
        sample[0] = data
        while mask:
            i = mask.bit_length()-1
            mask ^= 1<<i
            name = f'{key}:{i}'
            if name not in self.hits:
                self.hits[name] = [key,i//8,i%8,(before>>i)&1,0]
            self.hits[name][4] += 1

    def watch(self):
        if self.phase != 'learn':
            return
        valid = {k:v for k,v in self.samples.items() if k not in self.ignored and v[1]>=2 and v[0]}
        if valid:
            self.samples = valid
            self.phase = 'watch'

    def summary(self):
        eligible = sum(k not in self.ignored and v[1]>=2 and bool(v[0]) for k,v in self.samples.items())
        return dict(phase=self.phase,elapsed=int(time.monotonic()-self.start),eligible=eligible,
                    hits={k:v[:] for k,v in self.hits.items() if v[0] not in self.ignored})
