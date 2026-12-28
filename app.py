# CANlab 0.4 - global search, live bit inspector, initial Qt bridge and automatic DBC loading
import sys, datetime
from pathlib import Path
import cantools
from PyQt6.QtCore import QObject, pyqtSlot, QUrl
from PyQt6.QtGui import QGuiApplication
from PyQt6.QtQml import QQmlApplicationEngine
from hunt import Hunt
from engine import Engine, interfaces

root = Path.home()/'CANlabData'
root.mkdir(exist_ok=True)
bus = Engine()
class Bridge(QObject):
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
        with bus.lock:
            try:
                if bus.file:
                    bus.file.close()
                    bus.file = None
                    return 'Saved in ~/CANlabData'
                path = root/(bus.name+datetime.datetime.now().strftime('-%Y%m%d-%H%M%S-%f.log'))
                bus.file = path.open('x')
                return path.name
            except Exception as e:
                bus.file = None
                return str(e)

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

    @pyqtSlot(str,int,result='QVariantMap')
    def poll(self,key,col):
        with bus.lock:
            extra = bus.inspect(key,col)
            frames = bus.latest.copy()
            points = [d[col] for d in bus.hist.get(key,()) if col<len(d)]
            total = bus.total
            rec = bool(bus.file)
        decoded = ''
        if key in frames and self.db and bus.name!='Demo':
            try:
                msg = self.db.get_message_by_frame_id(int(key,16))
                if msg.is_extended_frame == (len(key)==8):
                    decoded = msg.name+'   '+ '   '.join(f'{k}: {v}' for k,v in msg.decode(frames[key]).items())
            except Exception:
                decoded = 'No matching decode'
        return dict(**extra,ids=sorted(frames),data={k:v.hex(' ').upper() for k,v in frames.items()},
                    points=points,total=total,rec=rec,status=bus.error or self.note,decoded=decoded)

app = QGuiApplication(sys.argv)
ui = QQmlApplicationEngine()
bridge = Bridge()
ui.rootContext().setContextProperty('api',bridge)
ui.load(QUrl.fromLocalFile(str(Path('Main.qml').resolve())))
if not ui.rootObjects():
    sys.exit(1)
try:
    sys.exit(app.exec())
finally:
    bus.close()
