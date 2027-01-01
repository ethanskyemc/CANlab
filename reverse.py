"""Reverse engineering analysis over recordings and frozen bus snapshots.

A field is described the way a DBC describes a signal: start, length, byte order.
Bit numbers are byte * 8 + bit, where bit 0 is the least significant bit.
"""
import bisect
import collections
import statistics

from capture import events, frames


def positions(start, length, big):
    n = start
    for _ in range(length):
        yield n
        n = (n - 1 if n % 8 else n + 15) if big else n + 1


def value(data, start, length, big, signed=False):
    result = 0
    for i, n in enumerate(positions(start, length, big)):
        if n // 8 >= len(data):
            return None
        bit = data[n // 8] >> (n % 8) & 1
        result = result << 1 | bit if big else result | bit << i
    if signed and result >> (length - 1):
        result -= 1 << length
    return result


def load(path):
    """Frames of one recording grouped by channel and ID."""
    rows = collections.defaultdict(list)
    for stamp, key, data in frames(path):
        if data:
            rows[key].append((stamp, data))
    if not rows:
        raise ValueError(f'{path.stem} has no data frames')
    return rows


def heat(rows):
    """Share of consecutive frames in which each bit changed."""
    size = min(len(data) for _, data in rows)
    flips = [0] * (size * 8)
    previous = None
    for _, data in rows:
        word = int.from_bytes(data[:size], 'little')
        changed = 0 if previous is None else word ^ previous
        while changed:
            low = changed & -changed
            flips[low.bit_length() - 1] += 1
            changed ^= low
        previous = word
    steps = max(1, len(rows) - 1)
    return [count / steps for count in flips]


def crc8(data, poly):
    crc = 0
    for byte in data:
        crc = CRC_TABLES[poly][crc ^ byte]
    return crc


def _table(poly):
    table = []
    for byte in range(256):
        for _ in range(8):
            byte = (byte << 1 ^ poly if byte & 0x80 else byte << 1) & 0xff
        table.append(byte)
    return table


CRC_TABLES = {0x1D: _table(0x1D), 0x2F: _table(0x2F)}


def counters(datas, size):
    """Bytes or nibbles that step by a fixed amount from frame to frame."""
    found = []
    for byte in range(size):
        parts = [(0, 8), (0, 4), (4, 4)]
        for shift, width in parts:
            modulo = 1 << width
            series = [d[byte] >> shift & modulo - 1 for d in datas]
            # A byte whose high half never moves holds a four bit counter, not an eight bit one.
            if width == 8 and len({d[byte] >> 4 for d in datas}) == 1:
                continue
            deltas = collections.Counter((b - a) % modulo for a, b in zip(series, series[1:]))
            step, count = deltas.most_common(1)[0]
            share = count / (len(series) - 1)
            if step in (1, 2, modulo - 1) and share >= .9 and len(set(series)) >= 4:
                found.append(dict(start=byte * 8 + shift, length=width, big=False,
                                  step=step, score=share))
                break
    return found


def checksum(datas, size, ident, skip):
    """The first byte that a common checksum of the other bytes predicts."""
    if size < 3:
        return None
    sample = datas[:: max(1, len(datas) // 1500)]
    number = int(ident, 16)
    address = (number & 0xff) + (number >> 8)
    varying = {i for i in range(size) if len({d[i] for d in sample}) > 1}
    order = [size - 1, 0] + list(range(1, size - 1))
    for byte in order:
        if byte in skip or byte not in varying or len({d[byte] for d in sample}) < 8:
            continue
        others = [d[:byte] + d[byte + 1:size] for d in sample]
        if len(set(others)) < 8:
            continue
        two = len(varying - {byte}) >= 2
        tries = []
        if two:
            xor = []
            for other in others:
                result = 0
                for item in other:
                    result ^= item
                xor.append(result)
            tries.append(('XOR', [d[byte] ^ x for d, x in zip(sample, xor)]))
            tries.append(('Sum', [(d[byte] - sum(o)) & 0xff for d, o in zip(sample, others)]))
            tries.append(('Sum + ID', [(d[byte] - sum(o) - address) & 0xff for d, o in zip(sample, others)]))
            tries.append(('Negated sum', [(d[byte] + sum(o)) & 0xff for d, o in zip(sample, others)]))
        for name, poly in (('CRC8 J1850', 0x1D), ('CRC8 0x2F', 0x2F)):
            tries.append((name, [d[byte] ^ crc8(o, poly) for d, o in zip(sample, others)]))
        for name, residue in tries:
            constant, count = collections.Counter(residue).most_common(1)[0]
            if count / len(sample) >= .98:
                return dict(start=byte * 8, length=8, big=False, method=name,
                            constant=constant, score=count / len(sample))
    return None


def classify(key, rows):
    """Counters, checksum and constant bits of one ID."""
    datas = [data for _, data in rows]
    size = min(map(len, datas))
    if len(datas) < 20:
        return dict(size=size, counters=[], checksum=None, constant=[])
    counted = counters(datas, size)
    check = checksum(datas, size, key.split(':')[-1], {c['start'] // 8 for c in counted if c['length'] == 8})
    rates = heat(rows)
    return dict(size=size, counters=counted, checksum=check,
                constant=[n for n, rate in enumerate(rates) if not rate])


def field_name(start, length, big=False):
    if length == 8 and start % 8 == (7 if big else 0):
        return f'B{start // 8}'
    if length == 1:
        return f'B{start // 8}.{start % 8}'
    ends = list(positions(start, length, big))
    first, last = ends[0], ends[-1]
    return f'B{first // 8}.{first % 8}–B{last // 8}.{last % 8}'


def row(key, start, length, big, kind, detail, score):
    return dict(ident=key, start=start, length=length, big=big, signed=False, kind=kind,
                field=field_name(start, length, big), detail=detail, score=round(score * 100))


def constant_summary(constant, size):
    whole = [b for b in range(size) if all(b * 8 + i in constant for i in range(8))]
    part = [f'B{n // 8}.{n % 8}' for n in sorted(constant) if n // 8 not in whole]
    names = [f'B{b}' for b in whole] + part
    return ', '.join(names[:12]) + (f' and {len(names) - 12} more' if len(names) > 12 else '')


def identify(recordings):
    """Counters, checksums and constant bits in one or more loaded recordings."""
    merged = collections.defaultdict(list)
    for recording in recordings:
        for key, rows in recording.items():
            merged[key].append(classify(key, rows))
    result = []
    for key, found in sorted(merged.items()):
        total = len(found)
        for c in found[0]['counters']:
            same = [x for f in found for x in f['counters']
                    if (x['start'], x['length']) == (c['start'], c['length'])]
            result.append(row(key, c['start'], c['length'], False, 'Counter',
                              f'steps by {c["step"]} · in {len(same)} of {total} logs',
                              min(x['score'] for x in same) * len(same) / total))
        check = found[0]['checksum']
        if check:
            same = [f['checksum'] for f in found if f['checksum'] and
                    (f['checksum']['start'], f['checksum']['method']) == (check['start'], check['method'])]
            result.append(row(key, check['start'], 8, False, 'Checksum',
                              f'{check["method"]}, constant 0x{check["constant"]:02X} · in {len(same)} of {total} logs',
                              min(x['score'] for x in same) * len(same) / total))
        constant = set(found[0]['constant']).intersection(*(f['constant'] for f in found[1:]))
        if constant:
            result.append(dict(ident=key, start=min(constant), length=1, big=False, signed=False,
                               kind='Constant', field=f'{len(constant)} bits',
                               detail=constant_summary(constant, found[0]['size']), score=100))
    return result


def discover(recordings):
    """Bytes that carry information, ranked by how much recordings differ."""
    total = len(recordings)
    keys = sorted(set().union(*recordings))
    result = []
    for key in keys:
        present = [r[key] for r in recordings if key in r]
        found = [classify(key, rows) for rows in present]
        size = min(f['size'] for f in found)
        known = set()
        for f in found:
            for c in f['counters']:
                known.update(positions(c['start'], c['length'], False))
            if f['checksum']:
                known.update(range(f['checksum']['start'], f['checksum']['start'] + 8))
        rates = [heat(rows) for rows in present]
        for byte in range(size):
            bits = [n for n in range(byte * 8, byte * 8 + 8)
                    if n not in known and any(r[n] for r in rates)]
            steady = {tuple(rows[0][1][byte:byte + 1]) for rows in present}
            if not bits:
                # Steady inside every log but different between logs is still a lead.
                if len(steady) > 1 and not known.intersection(range(byte * 8, byte * 8 + 8)):
                    result.append(row(key, byte * 8, 8, False, 'Differs between logs',
                                      'values ' + ', '.join(sorted(f'{v[0]:02X}' for v in steady)), .6))
                continue
            low, high = bits[0], bits[-1]
            mask = (1 << high - low + 1) - 1
            values = {data[byte] >> low % 8 & mask for rows in present for _, data in rows}
            active = sum(any(r[n] for n in bits) for r in rates)
            kind = 'Switch or state' if len(values) <= 6 else 'Value'
            # A field that moves in only some logs is the most useful clue.
            score = .9 if 0 < active < total else .7 if kind == 'Switch or state' else .5
            result.append(row(key, low, high - low + 1, False, kind,
                              f'changes in {active} of {total} logs · {len(values)} values · '
                              f'seen in {len(present)} of {total}', score))
    return sorted(result, key=lambda r: (-r['score'], r['ident'], r['start']))


def event_times(path):
    """Marks and the rising edge of each coach input, in seconds since the epoch."""
    times = []
    held = False
    side = path.with_suffix('.jsonl')
    if side.is_file():
        for e in events(side):
            if e.get('kind') == 'mark':
                times.append(e['t'])
            elif e.get('kind') == 'input':
                active = (e.get('value') or 0) > 0
                if active and not held:
                    times.append(e['t'])
                held = active
    return sorted(times)


def correlate(recording, times, window=1.0):
    """Score each bit by how often it changes just after an event, against its usual rate."""
    if not times:
        raise ValueError('No events. Mark some while recording, or type their times in seconds.')
    first = min(rows[0][0] for rows in recording.values())
    last = max(rows[-1][0] for rows in recording.values())
    lead = .1
    quiet = []
    start = first
    while start + window + lead <= last:
        if not any(start - window - lead < t < start + window + lead for t in times):
            quiet.append(start)
        start += window + lead
    result = []
    for key, rows in recording.items():
        size = min(len(data) for _, data in rows)
        changes = collections.defaultdict(list)
        previous = None
        for stamp, data in rows:
            word = int.from_bytes(data[:size], 'little')
            changed = 0 if previous is None else word ^ previous
            while changed:
                low = changed & -changed
                changes[low.bit_length() - 1].append(stamp)
                changed ^= low
            previous = word
        best = {}
        for bit, moments in changes.items():
            delays = []
            for t in times:
                i = bisect.bisect_left(moments, t - lead)
                if i < len(moments) and moments[i] <= t + window:
                    delays.append(moments[i] - t)
            if not delays:
                continue
            usual = 0
            for start in quiet:
                i = bisect.bisect_left(moments, start)
                usual += i < len(moments) and moments[i] <= start + window + lead
            usual = usual / len(quiet) if quiet else min(1, len(moments) * (window + lead) / max(window, last - first))
            rate = len(delays) / len(times)
            # Few events cannot prove much, so the score is shrunk toward zero.
            score = max(0, rate - usual) * len(times) / (len(times) + 1)
            if score >= .4:
                item = (score, -statistics.median(delays), bit, len(delays), usual)
                best.setdefault(bit // 8, []).append(item)
        for found in best.values():
            score, delay, bit, hits, usual = max(found)
            bits = sorted(n for s, _, n, _, _ in found if s >= score - .05)
            low, high = bits[0], bits[-1]
            result.append(row(key, low, high - low + 1, False, 'Follows events',
                              f'{hits} of {len(times)} events · {usual:.0%} background · {-delay * 1000:.0f} ms after',
                              score))
    return sorted(result, key=lambda r: (-r['score'], r['ident'], r['start']))[:100]


def compare(before, after):
    """Bits that changed between two bus snapshots, ignoring bits that were already busy."""
    result = []
    for key in sorted(set(before.latest) | set(after.latest)):
        fresh = after.count[key] - before.count[key]
        if key not in before.latest:
            result.append(row(key, 0, 8, False, 'New ID', 'first seen after the action', 1))
            continue
        if fresh <= 0:
            result.append(row(key, 0, 8, False, 'Stopped', 'no frames since the first snapshot', .8))
            continue
        old = before.latest[key]
        history = list(before.hist[key])
        recent = list(after.hist[key])[-fresh:]
        for byte in range(len(old)):
            busy = 0
            for a, b in zip(history, history[1:]):
                if byte < len(a) and byte < len(b):
                    busy |= a[byte] ^ b[byte]
            # A byte with many values is a counter or sensor, so all of it is noise.
            if len({d[byte] for d in history if byte < len(d)}) > 4:
                continue
            seen = [d[byte] for d in recent if byte < len(d)]
            if not seen:
                continue
            changed = 0
            for v in seen:
                changed |= v ^ old[byte]
            changed &= ~busy & 0xff
            if not changed:
                continue
            low = (changed & -changed).bit_length() - 1
            length = changed.bit_length() - low
            held = (seen[-1] ^ old[byte]) & changed
            moved = next(v for v in seen if (v ^ old[byte]) & changed)
            result.append(row(key, byte * 8 + low, length, False, 'Changed' if held else 'Pulsed',
                              f'{old[byte]:02X} → {moved:02X}' + ('' if held else f' → {seen[-1]:02X}'),
                              1 if held else .7))
    return sorted(result, key=lambda r: (-r['score'], r['ident'], r['start']))


def series(recording, specs, buckets=500):
    """Decoded values for a few fields, thinned without losing short pulses."""
    first = min(rows[0][0] for rows in recording.values())
    last = max(rows[-1][0] for rows in recording.values())
    width = max(1e-6, last - first) / buckets
    result = []
    for spec in specs:
        points = []
        bucket = None
        low = high = None

        def flush():
            if low:
                # Lists, not tuples: QML only reads lists as arrays.
                points.extend(list(p) for p in sorted({low, high}))

        for stamp, data in recording.get(spec['ident'], []):
            v = value(data, spec['start'], spec['length'], spec['big'], spec.get('signed', False))
            if v is None:
                continue
            item = (round(stamp - first, 4), v)
            n = int((stamp - first) / width)
            if n != bucket:
                flush()
                bucket, low, high = n, item, item
            else:
                low = item if v < low[1] else low
                high = item if v > high[1] else high
        flush()
        values = [p[1] for p in points]
        result.append(dict(points=points, low=min(values, default=0), high=max(values, default=0)))
    return dict(duration=last - first, series=result)
