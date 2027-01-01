# CANlab 0.7.0 - Reverse engineering toolkit
from lab import Lab
from preferences import Preferences
from projects import Projects
from dbc_window import Editor
from toolkit import Toolkit
import threading, os, sys, datetime, json, time
from pathlib import Path
import cantools
from PyQt6.QtCore import QObject, QEvent, pyqtSlot, QUrl
from PyQt6.QtWidgets import QApplication, QFileDialog
from PyQt6.QtQml import QQmlApplicationEngine
from hunt import Hunt
from engine import Engine, interfaces

os.environ.setdefault('QT_QUICK_CONTROLS_STYLE','Basic')
if '--smoke-test' in sys.argv:
    import tempfile
    scratch=tempfile.TemporaryDirectory()
    root=Path(scratch.name)
else:
    root = Path.home()/'CANlabData'
root.mkdir(exist_ok=True)
bus = Engine()
class Bridge(QObject):
    devices=[]
    scanning=False
    scanError=''
    @pyqtSlot(result='QVariantMap')
    def adapters(self):
        if sys.platform=='darwin' and not self.scanning:
            self.scanning=True
            def scan():
                try:
                    from kvaser_mac import KvaserMacBus
                    self.devices=[str(c['channel']) for c in KvaserMacBus._detect_available_configs()]
                    self.scanError=''
                except Exception as exc:
                    self.scanError=str(exc)
                    self.devices=[]
                finally:
                    self.scanning=False
            threading.Thread(target=scan,daemon=True).start()
        return dict(mac=sys.platform=='darwin',channels=self.devices,error=self.scanError)

    @pyqtSlot(result='QVariantMap')
    def presets(self):
        try:
            data=json.loads((root/'connections.json').read_text())
            if isinstance(data,dict):
                return data
        except (OSError,ValueError):
            pass
        return {}

    @pyqtSlot(str,str,result=str)
    def savePreset(self,name,raw):
        try:
            data=self.presets()
            if raw:
                data[name]=json.loads(raw)
            else:
                data.pop(name,None)
            tmp=root/'connections.tmp'
            tmp.write_text(json.dumps(data))
            tmp.replace(root/'connections.json')
            return ''
        except Exception as e:
            return str(e)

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
            if bus.sim.channel:
                return 'Stop transmission first'
            if bus.file:
                return 'Stop recording first'
            configs=json.loads(raw)
            target=None
            if len(configs)==2 and configs[1][0]=='Cayenne':
                _,port,channel=configs.pop()
                if configs[0][0]!='Replay' or channel not in ('A','B') or port not in self.serialPorts():
                    return 'Choose the CayenneBench USB port and replay channel'
                target=(port,channel)
            for kind,addr,port in configs:
                if kind=='Kvaser Mac' and (addr not in self.devices or not port.isdigit() or not 1<=int(port)<=1000000):
                    return 'Select a detected Kvaser channel and a bitrate in bit/s'
                if kind=='SocketCAN' and addr not in interfaces()[1:]:
                    return 'Select a configured SocketCAN device'
                if kind=='Replay':
                    if not Path(addr).is_file() or float(port) not in (.25,.5,1,2,4):
                        return 'Choose a log and playback speed'
                elif kind in ('WiCAN Pro','WiCAN GMLAN','USB SLCAN'):
                    if not addr or not 0<int(port)<=(4000000 if kind=='USB SLCAN' else 65535):
                        return 'Check address and port or baud rate'
            if len(configs)==2 and (configs[0][1:]==configs[1][1:] or
                    (configs[0][:2]==configs[1][:2] and configs[0][0] in ('USB SLCAN','Kvaser Mac'))):
                return 'Choose different endpoints'
            if target:
                bus.configure(configs,target)
            else:
                bus.configure(configs)
            self.frozen = None
            self.reload()
            return ''
        except Exception as exc:
            return str(exc)

    @pyqtSlot(result='QVariantMap')
    def simulator(self):
        return bus.sim.info()

    @pyqtSlot(str, str, result=str)
    def benchRequest(self, path, payload):
        try:
            return json.dumps(bus.sim.dashboard(path, json.loads(payload)))
        except Exception as error:
            return json.dumps({'error': str(error)})

    @pyqtSlot(result=str)
    def exportBenchDbc(self):
        from simulator import DBC
        destination = QFileDialog.getSaveFileName(None, 'Save Generic ICE DBC',
                                                  'generic_ice.dbc', 'DBC (*.dbc)')[0]
        if destination:
            try:
                Path(destination).write_bytes(DBC.read_bytes())
                return 'DBC saved'
            except OSError as error:
                return str(error)
        return ''

    @pyqtSlot(str, int, bool, str, result=str)
    def startSimulator(self, channel, network, dynamic, inputs):
        try:
            bus.sim.start(channel, network, dynamic, json.loads(inputs))
            return ''
        except Exception as error:
            return str(error)

    @pyqtSlot(str)
    def updateSimulator(self, inputs):
        try:
            bus.sim.update(json.loads(inputs))
        except (ValueError, TypeError):
            bus.sim.stop()

    @pyqtSlot()
    def stopSimulator(self):
        bus.sim.stop()

    @pyqtSlot()
    def stopPlayback(self):
        if bus.name=='Replay':
            bus.stop.set()

    @pyqtSlot()
    def pauseReplay(self):
        if bus.pause.is_set():
            bus.pause.clear()
        else:
            bus.pause.set()

    db = None
    databases = {}
    frozen = None
    note = ''

    @pyqtSlot(bool)
    def freeze(self, enabled):
        self.frozen = bus.snapshot() if enabled else None

    @pyqtSlot(str, result=str)
    def selectVehicle(self, name):
        try:
            projects.select_vehicle(name)
            return ''
        except (ValueError, OSError) as exc:
            return str(exc)

    @pyqtSlot(str, result=str)
    def playRecording(self, name):
        if name not in lab.logs():
            return 'Choose a completed recording'
        if bus.sim.channel:
            return 'Stop transmission first'
        return self.configure(json.dumps([['Replay', str(lab.root / (name + '.log')), '1']]))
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
        self.databases = {}
        labels = []
        for channel in ('A', 'B'):
            path = projects.db_path(channel)
            try:
                if path.exists():
                    self.databases[channel] = cantools.database.load_file(str(path))
                    labels.append(channel + ' · ' + str(len(self.databases[channel].messages)) + ' messages')
                else:
                    labels.append(channel + ' · No DBC')
            except Exception as exc:
                labels.append(channel + ' · ' + str(exc))
        self.db = self.databases.get('A')
        self.note = '   /   '.join(labels)

    def decoder(self, key):
        return self.databases.get(key.partition(':')[0] if ':' in key else 'A')

    @pyqtSlot(result=str)
    def record(self):
        if bus.name=="Replay": return "Replay is offline"
        if not bus.config: return "Connect an interface first"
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
        source = self.frozen or bus
        with source.lock:
            extra = source.inspect(key,col)
            frames = source.latest.copy()
            points = [d[col] for d in source.hist.get(key,()) if col<len(d)]
            history=list(source.hist.get(key,()))
            changed=[k for k,v in source.changed.items() if getattr(source, "timestamp", time.monotonic())-v<.6]
            recent=list(source.recent)
            total = source.total
            rec = bool(bus.file)
        ident=key.split(':')[-1]
        decoded = ''
        signals=[]
        if plot in ('LE16','BE16'):
            points=[int.from_bytes(d[col:col+2],'little' if plot=='LE16' else 'big') for d in history if len(d)>col+1]
        elif plot.startswith('Bit '):
            points=[(v>>int(plot[-1]))&1 for v in points]
        decoder = self.decoder(key)
        if bus.sim.channel and key.startswith(bus.sim.channel + ':'):
            if not hasattr(self, 'sim_db'):
                from simulator import DBC
                self.sim_db = cantools.database.load_file(str(DBC))
            decoder = self.sim_db
        if key in frames and decoder:
            try:
                msg = decoder.get_message_by_frame_id(int(ident,16) | (0x80000000 if len(ident)==8 else 0))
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
                    points=points,total=total,rec=rec,status=bus.error or (bus.states.get("A","") if bus.name=="Replay" else self.note),decoded=decoded)

try:
    from PyQt6.QtWebEngineQuick import QtWebEngineQuick
    QtWebEngineQuick.initialize()
    web_available = True
except ImportError:
    web_available = False

app = QApplication(sys.argv)
preferences = Preferences(root)
preferences.setParent(app)
app.setApplicationName('CANlab')
app.setApplicationVersion('0.7.0')
ui = QQmlApplicationEngine()
bridge = Bridge()
lab=Lab(root,bus,bridge)
projects=Projects(root,lab,bridge)
projects.editor=Editor(projects)
toolkit=Toolkit(lab,bus)
ui.rootContext().setContextProperty('toolkit',toolkit)
ui.rootContext().setContextProperty('dbc',projects.editor)
ui.rootContext().setContextProperty('projects',projects)
ui.rootContext().setContextProperty('lab',lab)
ui.rootContext().setContextProperty('api',bridge)
ui.rootContext().setContextProperty('theme',preferences)
ui.rootContext().setContextProperty('webAvailable',web_available)
ui.load(QUrl.fromLocalFile(str(Path(__file__).resolve().with_name('Main.qml'))))
if not ui.rootObjects():
    sys.exit(1)
class QuitGuard(QObject):
    # Cmd+Q and the Dock quit without closing the window first, which would drop a DBC draft.
    def eventFilter(self,obj,event):
        if event.type()==QEvent.Type.Quit:
            bus.sim.stop()
        if event.type()==QEvent.Type.Quit and projects.editor.dirty:
            ui.rootObjects()[0].close()
            event.ignore()
            return True
        return False
guard=QuitGuard()
app.installEventFilter(guard)
if '--smoke-test' in sys.argv:
    from PyQt6.QtCore import QTimer
    def check_launch():
        import traceback
        try:
            from vin import VehicleDialog
            dialog=VehicleDialog({})
            dialog.show()
            dialog.vin.setText('1HGCM82633A004352')
            dialog.offline.click()
            assert dialog.table.rowCount() and dialog.name.text()
            dialog.apply.click()
            assert dialog.attrs['VIN']['value']=='1HGCM82633A004352'
            window=ui.rootObjects()[0]
            window.draft('310   B1    +90.0%    +0 ms    n=40')
            assert projects.editor.project=='Default'
            assert not projects.editor.unsaved()
            projects.editor.text+=' '
            quit_request=QEvent(QEvent.Type.Quit)
            QApplication.sendEvent(app,quit_request)
            assert not quit_request.isAccepted() and window.isVisible()
            projects.editor.text=projects.editor.saved
            assert 'error' not in projects.execute('example','null')
            assert projects.execute('track','"Speed-demo.csv"')['points']
            window.manager()
            bridge.savePreset('smoke',json.dumps([['Kvaser Mac','0','500000']]))
            assert bridge.presets()['smoke'][0][1]=='0'
            assert bridge.poll('A:123',0,'Byte')['total']>0
            from simulator import DBC, load_model
            assert len(cantools.database.load_file(str(DBC)).messages) == 29
            model = load_model()
            session = model.create_session(1, False)
            model.destroy_session(session)
            assert not bridge.simulator()['active']
            if web_available:
                assert (DBC.parent / 'data/index.html').is_file()
                assert len(json.loads(bridge.benchRequest('simulation/schema', '{}'))['modules']) == 10
            assert not bridge.scanError,bridge.scanError
            # Exercise the real connection form validator without opening a vehicle bus.
            check=Bridge()
            check.devices=['0']
            calls=[]
            bus.configure=calls.append
            for rate in ('50000','125000','250000','500000','1000000'):
                pair=[['Kvaser Mac','0',rate],['WiCAN Pro','192.168.0.10','3333']]
                assert check.configure(json.dumps(pair))==''
                assert calls[-1]==pair
            for invalid in (['WiCAN Pro','localhost','500000'],['Kvaser Mac','0','1000001'],['Kvaser Mac','0','0']):
                assert check.configure(json.dumps([invalid]))
            assert len(calls)==5
            print('Demo, profile and bitrate validation OK',flush=True)
            app.exit(0)
        except Exception as exc:
            traceback.print_exc()
            app.exit(1)
    bridge.savePreset("@last",json.dumps([["Kvaser Mac","0","500000"],["WiCAN Pro","192.168.0.10","3333"]]))
    ui.rootObjects()[0].manager()
    QTimer.singleShot(4000,check_launch)
try:
    sys.exit(app.exec())
finally:
    if lab.stream: lab.record()
    bus.close()
