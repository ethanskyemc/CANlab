# CANlab 0.5.0 - global search, live bit inspector, initial Qt bridge and automatic DBC loading
from lab import Lab
import sys, datetime, json, time
from pathlib import Path
import cantools
from PyQt6.QtCore import QObject, pyqtSlot, QUrl
from PyQt6.QtWidgets import QApplication, QFileDialog
from PyQt6.QtQml import QQmlApplicationEngine
from hunt import Hunt
from engine import Engine, interfaces

root = Path.home()/'CANlabData'
root.mkdir(exist_ok=True)
bus = Engine()
class Bridge(QObject):
    @pyqtSlot(result='QStringList')
    def serialPorts(self):
        try:
            from serial.tools.list_ports import comports
            return [p.device for p in comports()]
        except ImportError:
            return []

    @pyqtSlot(result=str)
    def chooseLog(self):
        return QFileDialog.getOpenFileName(None,'Open candump recording',str(root),'CAN logs (*.log *.txt);;All files (*)')[0]

    @pyqtSlot(str,result=str)
    def configure(self,raw):
        try:
            if bus.file:
                return 'Stop recording first'
            configs=json.loads(raw)
            for kind,addr,port in configs:
                if kind=='SocketCAN' and addr not in interfaces()[1:]:
                    return 'Select a configured SocketCAN device'
                if kind=='Replay':
                    if not Path(addr).is_file() or float(port) not in (.25,.5,1,2,4):
                        return 'Choose a log and playback speed'
                elif kind not in ('SocketCAN','Demo'):
                    if not addr or not 0<int(port)<=(4000000 if kind=='USB SLCAN' else 65535):
                        return 'Check address and port or baud rate'
            if len(configs)==2 and configs[0][1:]==configs[1][1:]:
                return 'Choose different endpoints'
            bus.configure(configs)
            self.reload()
            return ''
        except Exception as exc:
            return str(exc)

    @pyqtSlot()
    def pauseReplay(self):
        if bus.pause.is_set():
            bus.pause.clear()
        else:
            bus.pause.set()

    db = None
    note = ''
    @pyqtSlot(result='QStringList')
    def scan(self):
        return interfaces()

    @pyqtSlot(str)
    def connectBus(self,name):
        if name in interfaces():
            bus.start(name)
            self.reload()

    @pyqtSlot()
    def reload(self):
        self.db = None
        self.note = 'No active.dbc'
        try:
            if (root/'active.dbc').exists():
                self.db = cantools.database.load_file(str(root/'active.dbc'))
                self.note = 'DBC loaded'
        except Exception as e:
            self.note = str(e)

    @pyqtSlot(result=str)
    def record(self):
        if bus.name=="Replay": return "Replay is offline"
        return lab.record()

    @pyqtSlot(str)
    def baseline(self,key):
        with bus.lock:
            if key in bus.latest:
                bus.base[key] = bus.latest[key]
                bus.activity = {k:v for k,v in bus.activity.items() if k[0]!=key}

    @pyqtSlot(str)
    def action(self,command):
        with bus.lock:
            if command == 'learn':
                bus.hunt = Hunt('learn')
            elif command == 'watch':
                bus.hunt.watch()
            elif command == 'reset':
                bus.hunt = Hunt()
            elif command == 'demo' and bus.name == 'Demo':
                bus.switch = not bus.switch

    @pyqtSlot(str,int,str,result='QVariantMap')
    def poll(self,key,col,plot):
        with bus.lock:
            extra = bus.inspect(key,col)
            frames = bus.latest.copy()
            points = [d[col] for d in bus.hist.get(key,()) if col<len(d)]
            history=list(bus.hist.get(key,()))
            changed=[k for k,v in bus.changed.items() if time.monotonic()-v<.6]
            recent=list(bus.recent)
            total = bus.total
            rec = bool(bus.file)
        ident=key.split(':')[-1]
        decoded = ''
        signals=[]
        if plot in ('LE16','BE16'):
            points=[int.from_bytes(d[col:col+2],'little' if plot=='LE16' else 'big') for d in history if len(d)>col+1]
        elif plot.startswith('Bit '):
            points=[(v>>int(plot[-1]))&1 for v in points]
        if key in frames and self.db and bus.name!='Demo':
            try:
                msg = self.db.get_message_by_frame_id(int(ident,16))
                if msg.is_extended_frame == (len(ident)==8):
                    signals=['DBC '+sig.name for sig in msg.signals]
                    if plot in signals:
                        points=[]
                        for d in history:
                            try:
                                v=msg.decode(d,decode_choices=False).get(plot[4:])
                                if isinstance(v,(int,float)):
                                    points.append(float(v))
                            except Exception:
                                pass
                    decoded = msg.name+'   '+ '   '.join(f'{k}: {v}' for k,v in msg.decode(frames[key]).items())
            except Exception:
                decoded = 'No matching decode'
        return dict(**extra,signals=signals,changed=changed,paused=bus.pause.is_set(),
                    links='   '.join(f'{ch}  {cfg[0]} • {bus.states.get(ch,"")}' for ch,cfg in zip('AB',bus.config)),recent=[[datetime.datetime.fromtimestamp(t).strftime('%H:%M:%S.%f')[:-3],k,'Extended' if len(k.split(":")[-1])==8 else 'Standard',d.hex(' ').upper()] for t,k,d in recent],ids=sorted(frames),data={k:v.hex(' ').upper() for k,v in frames.items()},
                    points=points,total=total,rec=rec,status=bus.error or self.note,decoded=decoded)

app = QApplication(sys.argv)
ui = QQmlApplicationEngine()
bridge = Bridge()
lab=Lab(root,bus,bridge)
ui.rootContext().setContextProperty('lab',lab)
ui.rootContext().setContextProperty('api',bridge)
ui.load(QUrl.fromLocalFile(str(Path('Main.qml').resolve())))
if not ui.rootObjects():
    sys.exit(1)
try:
    sys.exit(app.exec())
finally:
    if lab.stream: lab.record()
    bus.close()
