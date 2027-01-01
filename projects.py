# CANlab 0.6.1 | Project folders, DBC revisions and GNSS review
import json
import hashlib
import re
import shutil
import threading
import time
from pathlib import Path
import cantools
from PyQt6.QtCore import QObject,pyqtSlot
from PyQt6.QtWidgets import QFileDialog
from recording_import import import_recording
from analysis_tools import add_signal, candidate_fields, read_track, speed_matches


class Projects(QObject):
    def __init__(self,root,lab,bridge):
        super().__init__()
        self.base,self.lab,self.bridge=root,lab,bridge
        self.folder=root/'Projects'
        self.folder.mkdir(exist_ok=True)
        self.current='Default'
        self.result={}
        self.busy=False
        self.original=None
        self.vehicle = ''
        self.channel = 'A'
        self.points=[]
        self.editor=None
        self.importing=False
        self.import_result={}

    @pyqtSlot(result='QVariantMap')
    def state(self):
        path=self.lab.root
        return dict(current=self.current, projects=['Default']+sorted(p.name for p in self.folder.iterdir()
                    if p.is_dir() and not p.is_symlink()),logs=self.lab.logs(),
                    tracks=sorted(p.name for p in (path/'tracks').glob('*') if p.suffix.lower() in ('.gpx','.csv')),
                    folder=str(path))

    def activate(self,name):
        if self.lab.stream or self.lab.busy or self.busy or self.importing:
            raise ValueError('Finish recording and analysis first')
        if self.editor and self.editor.dirty:
            raise ValueError('Save or discard the DBC editor draft first')
        if not re.fullmatch(r'[\w][\w .-]{0,59}',name):
            raise ValueError('Enter a project name starting with a letter or number')
        path=self.base if name=='Default' else self.folder/name
        if path.is_symlink():
            raise ValueError('Project must be a local directory')
        path.mkdir(exist_ok=True)
        self.current=name
        self.lab.root=path
        self.original=None
        self.lab.fields={}
        self.lab.output=[]
        self.points=[]
        self.result={}
        self.bridge.reload()

    def db_path(self, channel=None):
        channel = channel or self.channel
        if channel not in ('A', 'B'):
            raise ValueError('Select channel A or B')
        folder = self.lab.root
        if self.vehicle:
            key = hashlib.sha256(self.vehicle.encode()).hexdigest()
            folder = folder / 'vehicles' / key
        return folder / ('active.dbc' if channel == 'A' else 'active-B.dbc')

    def select_vehicle(self, name):
        if name == self.vehicle:
            return
        if name and name not in self.lab.profiles:
            raise ValueError('Save the vehicle profile first')
        if self.lab.stream or self.busy or self.lab.busy or self.importing:
            raise ValueError('Finish recording and analysis first')
        if self.editor and self.editor.dirty:
            raise ValueError('Save or discard the DBC editor draft first')
        self.vehicle = name
        self.original = None
        self.bridge.reload()

    def select_channel(self, channel):
        if self.editor and self.editor.dirty and channel != self.channel:
            raise ValueError('Save or discard the DBC editor draft first')
        self.db_path(channel)
        self.channel = channel

    def read_db(self):
        path=self.db_path()
        self.original=path.read_bytes() if path.exists() else None
        return (self.original or b'').decode('cp1252').replace('\r\n','\n')

    def save_db(self,text):
        db=cantools.database.load_string(text,'dbc',strict=True)
        path=self.db_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        if (path.read_bytes() if path.exists() else None)!=self.original:
            raise ValueError('DBC changed on disk. Reload before saving.')
        data=text.encode('cp1252')
        if self.original is not None:
            revisions=path.parent/'revisions'
            revisions.mkdir(exist_ok=True)
            prefix = 'B-' if self.channel == 'B' else ''
            (revisions/f'{prefix}{time.time_ns()}.dbc').write_bytes(self.original)
        tmp=path.with_suffix('.dbc.tmp')
        tmp.write_bytes(data)
        tmp.replace(path)
        self.original=data
        self.bridge.reload()
        return f'Channel {self.channel} saved • {len(db.messages)} messages'

    @pyqtSlot(str, result=str)
    def chooseRecording(self, title):
        return QFileDialog.getOpenFileName(None, title, str(self.lab.root),
            'CAN recordings (*.log *.txt *.csv *.blf)')[0]

    @pyqtSlot(str, str, bool, str, result=str)
    def importRecording(self, first, second, align, offset):
        if self.importing or self.lab.stream or self.busy or self.lab.busy:
            return 'Finish recording, import or analysis first'
        self.importing = True
        self.import_result = {}
        folder = self.lab.root
        def worker():
            try:
                self.import_result = import_recording(folder, first, second, align, offset)
            except Exception as exc:
                self.import_result = dict(error=str(exc))
            finally:
                self.importing = False
        threading.Thread(target=worker, daemon=True).start()
        return ''

    @pyqtSlot(result='QVariantMap')
    def importResult(self):
        return dict(self.import_result, running=self.importing)

    def upload(self,kind):
        if kind == 'log':
            name = self.chooseRecording('Import recording')
            return import_recording(self.lab.root, name) if name else {}
        filters={'track':'GNSS (*.csv *.gpx)','dbc':'DBC (*.dbc)'}
        name=QFileDialog.getOpenFileName(None,'Import '+kind,str(self.lab.root),filters[kind])[0]
        if not name:
            return {}
        src=Path(name)
        if kind=='dbc':
            return dict(text=src.read_bytes().decode('cp1252'),status='Draft imported. Validate and save to activate.')
        read_track(src)
        path=self.lab.root/'tracks'
        path.mkdir(exist_ok=True)
        dest=path/src.name
        if dest.exists():
            raise ValueError('This filename already exists in the project')
        shutil.copyfile(src,dest)
        return dict(status='Imported '+src.name)

    @pyqtSlot(str,str,result='QVariantMap')
    def execute(self,action,payload):
        try:
            d=json.loads(payload)
            if action=='switch':
                self.activate(d)
                return dict(text=self.read_db(),status='Active project • '+self.current)
            if action=='read':
                return dict(text=self.read_db(),status='Loaded project database')
            if action=='save':
                return dict(status=self.save_db(d))
            if action=='validate':
                db=cantools.database.load_string(d,'dbc',strict=True)
                return dict(status=f'Valid • {len(db.messages)} messages • {sum(len(m.signals) for m in db.messages)} signals')
            if action=='candidate':
                return candidate_fields(d)
            if action=='add':
                return dict(text=add_signal(d['text'],d),status='Draft updated. Review and save to activate.')
            if action=='example':
                src=Path(__file__).resolve().parent/'examples'
                tracks=self.lab.root/'tracks'
                tracks.mkdir(exist_ok=True)
                dest=self.lab.root/'Speed-demo.log'
                track=tracks/'Speed-demo.csv'
                if dest.exists() or track.exists() or dest.with_suffix('.jsonl').exists():
                    raise ValueError('Speed-demo already exists. Select it in GNSS.')
                shutil.copyfile(src/track.name,track)
                shutil.copyfile(src/dest.name,dest)
                dest.with_suffix('.jsonl').write_text('')
                return dict(status='Added Speed-demo. Select both files in GNSS and load the track.')
            if action=='import':
                return self.upload(d)
            if action=='track':
                if d not in self.state()['tracks']:
                    raise ValueError('Select a track')
                self.points,km=read_track(self.lab.root/'tracks'/d)
                stride=max(1,len(self.points)//3000)
                return dict(points=self.points[::stride]+[self.points[-1]],
                            status=f'{len(self.points)} fixes   •   {km*.621371:.2f} mi   •   {max(p[3] for p in self.points)*.621371:.1f} mph peak')
            if action=='match':
                if self.busy or not self.points or d['log'] not in self.lab.logs():
                    raise ValueError('Select a completed recording and a GNSS track')
                path=self.lab.root/(d['log']+'.log')
                points=self.points
                offset=float(d['offset'])
                self.result={}
                self.busy=True
                def worker():
                    try:
                        hits=speed_matches(path,points,offset)
                        self.result=dict(hits=hits,status=f'{len(hits)} candidates • signed correlation')
                    except Exception as exc:
                        self.result=dict(error=str(exc))
                    finally:
                        self.busy=False
                threading.Thread(target=worker,daemon=True).start()
                return dict(status='Comparing GNSS speed with CAN signals…',running=True)
            if action=='results':
                return dict(self.result,running=self.busy)
            raise ValueError('Unknown operation')
        except Exception as exc:
            return dict(error=str(exc))
