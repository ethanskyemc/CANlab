"""Qt bridge for the reverse engineering toolkit."""
import json
import threading

from PyQt6.QtCore import QObject, pyqtSignal, pyqtSlot

import reverse

STATUSES = ('Unknown', 'Suspected', 'Confirmed')


class Toolkit(QObject):
    changed = pyqtSignal()

    def __init__(self, lab, bus):
        super().__init__()
        self.lab, self.bus = lab, bus
        self.busy = False
        self.output = {}
        self.cache = {}
        self.before = None

    def recording(self, name):
        if name not in self.lab.logs():
            raise ValueError('Choose a completed recording')
        path = self.lab.root / (name + '.log')
        stamp = path.stat()
        key = (str(path), stamp.st_mtime_ns, stamp.st_size)
        if key not in self.cache:
            if len(self.cache) >= 4:
                self.cache.pop(next(iter(self.cache)))
            self.cache[key] = reverse.load(path)
        return self.cache[key]

    @staticmethod
    def sized(results, recordings):
        """Add each frame length so a drafted DBC message gets the right DLC."""
        for item in results:
            item['dlc'] = next(len(r[item['ident']][0][1]) for r in recordings if item['ident'] in r)
        return results

    def analyse(self, action, data):
        if action == 'heat':
            rows = self.recording(data['name'])
            ids = []
            for key in sorted(rows):
                found = reverse.classify(key, rows[key])
                labels = {}
                for c in found['counters']:
                    for n in reverse.positions(c['start'], c['length'], False):
                        labels[n] = 'C'
                if found['checksum']:
                    for n in range(found['checksum']['start'], found['checksum']['start'] + 8):
                        labels[n] = 'Σ'
                rates = reverse.heat(rows[key])
                ids.append(dict(ident=key, count=len(rows[key]), rates=rates,
                                labels=[labels.get(n, '') for n in range(len(rates))]))
            return dict(ids=ids)
        if action in ('identify', 'discover'):
            names = data['names']
            if not names:
                raise ValueError('Select at least one recording')
            recordings = [self.recording(n) for n in names]
            find = reverse.identify if action == 'identify' else reverse.discover
            return dict(rows=self.sized(find(recordings)[:400], recordings))
        if action == 'events':
            rows = self.recording(data['name'])
            typed = data.get('times', '').replace(',', ' ').split()
            if typed:
                first = min(series[0][0] for series in rows.values())
                times = [first + float(t) for t in typed]
            else:
                times = reverse.event_times(self.lab.root / (data['name'] + '.log'))
            window = float(data['window'])
            if not 0.05 <= window <= 30:
                raise ValueError('Use a window between 0.05 and 30 seconds')
            return dict(rows=self.sized(reverse.correlate(rows, times, window), [rows]), events=len(times))
        if action == 'series':
            return reverse.series(self.recording(data['name']), data['specs'])
        raise ValueError('Unknown analysis')

    @pyqtSlot(str, str, result=str)
    def start(self, action, payload):
        if self.busy:
            return 'An analysis is still running'
        self.busy = True
        self.output = {}

        def work():
            try:
                self.output = self.analyse(action, json.loads(payload))
            except Exception as exc:
                self.output = dict(error=str(exc))
            finally:
                self.busy = False

        threading.Thread(target=work, daemon=True).start()
        return ''

    @pyqtSlot(result='QVariantMap')
    def result(self):
        return dict(running=True) if self.busy else dict(self.output, running=False)

    @pyqtSlot(result='QStringList')
    def recordings(self):
        return self.lab.logs()

    @pyqtSlot(str, result='QVariantMap')
    def snapshot(self, which):
        if not self.bus.latest:
            return dict(error='No frames yet. Connect, start Demo or replay a recording.')
        if which == 'before':
            self.before = self.bus.snapshot()
            return dict(ids=len(self.before.latest))
        # A reconnect replaces the bus state, so the old snapshot no longer compares.
        if self.before is None or self.before.stop is not self.bus.stop:
            self.before = None
            return dict(error='Take the first snapshot again')
        return dict(rows=reverse.compare(self.before, self.bus.snapshot())[:400])

    def path(self):
        return self.lab.root / 'signals.json'

    @pyqtSlot(result='QVariantList')
    def tracked(self):
        try:
            data = json.loads(self.path().read_text())
            return [s for s in data if isinstance(s, dict) and s.get('status') in STATUSES]
        except (OSError, ValueError, TypeError):
            return []

    @pyqtSlot(str, result=str)
    def track(self, raw):
        """Add or update one signal. An empty status removes it."""
        try:
            item = json.loads(raw)
            same = ('ident', 'start', 'length', 'big')
            saved = self.tracked()
            old = next((s for s in saved if all(s[k] == item[k] for k in same)), None)
            if not item.get('status', 'Unknown'):
                saved = [s for s in saved if s is not old]
            else:
                record = old or dict(name='', note='', status='Unknown', signed=False, detail='')
                record.update({k: v for k, v in item.items()
                               if k in same + ('name', 'note', 'status', 'signed', 'detail')})
                if record['status'] not in STATUSES:
                    raise ValueError('Choose Unknown, Suspected or Confirmed')
                record['field'] = reverse.field_name(record['start'], record['length'], record['big'])
                if old is None:
                    saved.append(record)
            tmp = self.path().with_suffix('.tmp')
            tmp.write_text(json.dumps(saved, indent=1))
            tmp.replace(self.path())
            self.changed.emit()
            return ''
        except (OSError, ValueError, KeyError, TypeError) as exc:
            return str(exc)
