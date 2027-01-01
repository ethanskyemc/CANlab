"""Convert external recordings to the paired candump and JSONL format CANlab uses."""
import csv
import heapq
import math
import re
import shutil
import tempfile
from pathlib import Path
from analysis_tools import timestamp
from links import frame

FORMATS = {'.log', '.txt', '.csv', '.blf'}


def blf_frames(path):
    from can import BLFReader
    with BLFReader(path) as reader:
        for msg in reader:
            if msg.is_error_frame:
                continue
            key = format(msg.arbitration_id, '08X' if msg.is_extended_id else '03X')
            payload = msg.data.hex()
            if msg.is_remote_frame:
                payload = 'R' + str(msg.dlc)
            elif msg.is_fd:
                flags = int(msg.bitrate_switch) | (int(msg.error_state_indicator) << 1)
                payload = '#' + str(flags) + payload
            yield msg.timestamp, str(msg.channel), key, payload


def csv_frames(path):
    with path.open(encoding='utf-8-sig', newline='') as stream:
        reader = csv.DictReader(stream)
        if not reader.fieldnames:
            raise ValueError('Missing CSV header')
        def normalize(key):
            return re.sub('[^a-z0-9]', '', key.lower())
        names = {normalize(key): key for key in reader.fieldnames}
        def column(*choices):
            return next((names[k] for k in choices if k in names), None)
        stamp = column('timestamp', 'time', 'seconds', 'times', 'timestamps', 'timems', 'timestampms')
        ident = column('id', 'canid', 'arbitrationid', 'identifier', 'idhex', 'frameid')
        channel = column('channel', 'bus', 'interface', 'network', 'busid')
        data = column('data', 'payload', 'bytes', 'datahex', 'hexdata')
        byte_cols = [column('b'+str(i), 'byte'+str(i), 'data'+str(i)) for i in range(64)]
        if not stamp or not ident or not (data or byte_cols[0]):
            raise ValueError('CSV needs timestamp, ID and data or B0…B7 columns')
        for row in reader:
            try:
                value = row[stamp].strip()
                t = float(value) / 1000 if normalize(stamp).endswith('ms') else timestamp(value)
                raw = row[ident].strip().upper().removeprefix('0X')
                if not re.fullmatch('[0-9A-F]{1,8}', raw):
                    raise ValueError('Invalid hexadecimal CAN ID')
                number = int(raw, 16)
                extended = column('extended', 'isextendedid', 'ide', 'isextended')
                ext = (row[extended].strip().lower() in ('1', 'true', 'yes', 'extended')
                       if extended else len(raw) == 8 or number > 0x7ff)
                key = format(number, '08X' if ext else '03X')
                body = row[data] if data else ' '.join(row[k] for k in byte_cols if k and row[k])
                payload = re.sub(r'(?i)0x|[\s,;:\-]', '', body.strip())
                if len(payload) > 16:
                    payload = '#0' + payload
                yield t, row[channel].strip() if channel else 'A', key, payload
            except (ValueError, TypeError, AttributeError) as exc:
                raise ValueError(f'CSV line {reader.line_num}: {exc}') from exc


def text_frames(path):
    with path.open(encoding='utf-8-sig', errors='replace') as stream:
        for line in stream:
            parts = line.split()
            if len(parts) < 3:
                continue
            try:
                t = float(parts[0].strip('()'))
            except ValueError:
                continue
            if '#' in parts[2]:
                key, payload = parts[2].split('#', 1)
            elif len(parts) >= 4 and parts[3].startswith('['):
                key = parts[2]
                payload = ''.join(parts[4:])
                if len(payload) > 16:
                    payload = '#0' + payload
            else:
                continue
            yield t, parts[1], key, payload


def normalized(path, forced=None, offset=0, align=False):
    if path.suffix.lower() not in FORMATS:
        raise ValueError('Choose a .log, .csv, .txt or .blf recording')
    if not path.is_file():
        raise ValueError('Select an existing recording')
    read = {'.blf': blf_frames, '.csv': csv_frames}.get(path.suffix.lower(), text_frames)
    names = {}
    previous = None
    for stamp, channel, key, payload in read(path):
        item = frame(key, payload)
        if not item or not math.isfinite(stamp):
            raise ValueError(f'{path.name}: invalid CAN frame or timestamp')
        if previous is None:
            origin = stamp if align else 0
        elif stamp < previous and forced:
            raise ValueError(f'{path.name}: paired logs must be in timestamp order')
        previous = stamp
        if channel not in names:
            if len(names) == 2 or (forced and names):
                raise ValueError(f'{path.name}: choose a single-bus file for each side of a pair')
            preferred = {'HSCAN': 'A', 'SWCAN': 'B', 'A': 'A', 'B': 'B'}.get(channel.upper())
            names[channel] = preferred if preferred and preferred not in names.values() else next(
                ch for ch in 'AB' if ch not in names.values())
        yield stamp - origin + offset, forced or names[channel], item[0] + item[2]
    if previous is None:
        raise ValueError(f'{path.name}: no timestamped CAN frames found')


def import_recording(folder, first, second=None, align=False, offset=0):
    first = Path(first)
    second = Path(second) if second else None
    if second and first.resolve() == second.resolve():
        raise ValueError('Choose different HSCAN and SWCAN recordings')
    offset = float(offset)
    if not math.isfinite(offset):
        raise ValueError('Enter a finite SWCAN offset in seconds')
    name = first.stem + (' + ' + second.stem if second else '')
    dest = folder / (name + '.log')
    if dest.exists() or dest.with_suffix('.jsonl').exists():
        raise ValueError('A recording with this name already exists in this project')
    rows = normalized(first, 'A' if second else None, align=align and bool(second))
    if second:
        rows = heapq.merge(rows, normalized(second, 'B', offset, align))
    with tempfile.TemporaryDirectory(dir=folder) as tmp:
        log = Path(tmp) / 'recording.log'
        side = log.with_suffix('.jsonl')
        counts = {'A': 0, 'B': 0}
        spans = {}
        with log.open('w') as stream:
            for stamp, channel, message in rows:
                stream.write(f'({stamp:.9f}) {channel} {message}\n')
                counts[channel] += 1
                spans[channel] = (spans.get(channel, (stamp,))[0], stamp)
        if second and (spans['A'][1] < spans['B'][0] or spans['B'][1] < spans['A'][0]):
            raise ValueError('These two logs do not overlap in time. Choose "Starting together", '
                             'or adjust the SWCAN offset.')
        if not second and first.suffix.lower() == '.log' and first.with_suffix('.jsonl').is_file():
            shutil.copyfile(first.with_suffix('.jsonl'), side)
        else:
            side.touch()
        log.rename(dest)
        try:
            side.rename(dest.with_suffix('.jsonl'))
        except OSError:
            dest.unlink()
            raise
    return dict(name=name, status=f'Imported {name} · A {counts["A"]:,} / B {counts["B"]:,} frames')
