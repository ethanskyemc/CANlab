# CANlab 0.6.1 | Project folders, DBC revisions and GNSS review
import json
import re
import shutil
import threading
import time
from pathlib import Path
import cantools
from PyQt6.QtCore import QObject,pyqtSlot
from PyQt6.QtWidgets import QFileDialog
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
        self.points=[]

    @pyqtSlot(str)
    def openEditor(self,hit):
        from dbc_window import DatabaseWindow
        from PyQt6.QtWidgets import QMessageBox
        try:
            if not getattr(self,'editor',None) or not self.editor.isVisible():
                self.editor=DatabaseWindow(self)
            self.editor.show()
            self.editor.raise_()
            self.editor.activateWindow()
            if hit:
                self.editor.candidate(hit)
        except Exception as error:
            QMessageBox.warning(None,'DBC editor',str(error))

    @pyqtSlot(result='QVariantMap')
    def state(self):
        path=self.lab.root
        return dict(current=self.current, projects=['Default']+sorted(p.name for p in self.folder.iterdir()
                    if p.is_dir() and not p.is_symlink()),logs=self.lab.logs(),
                    tracks=sorted(p.name for p in (path/'tracks').glob('*') if p.suffix.lower() in ('.gpx','.csv')),
                    folder=str(path))

    def activate(self,name):
        if self.lab.stream or self.lab.busy or self.busy:
            raise ValueError('Finish recording and analysis first')
        if not re.fullmatch(r'[\w][\w .-]{0,59}',name):
            raise ValueError('Enter a project name starting with a letter or number')
        path=self.base if name=='Default' else self.folder/name
        if path.is_symlink():
            raise ValueError('Project must be a local directory')
        path.mkdir(exist_ok=True)
        self.current=name
        self.lab.root=path
        self.lab.fields={}
        self.lab.output=[]
        self.points=[]
        self.result={}
        self.bridge.reload()

    def read_db(self):
        path=self.lab.root/'active.dbc'
        self.original=path.read_bytes() if path.exists() else None
        return (self.original or b'').decode('cp1252').replace('\r\n','\n')

    def save_db(self,text):
        db=cantools.database.load_string(text,'dbc',strict=True)
        path=self.lab.root/'active.dbc'
        if (path.read_bytes() if path.exists() else None)!=self.original:
            raise ValueError('DBC changed on disk. Reload before saving.')
        data=text.encode('cp1252')
        if self.original is not None:
            revisions=path.parent/'revisions'
            revisions.mkdir(exist_ok=True)
            (revisions/f'{time.time_ns()}.dbc').write_bytes(self.original)
        tmp=path.with_suffix('.dbc.tmp')
        tmp.write_bytes(data)
        tmp.replace(path)
        self.original=data
        self.bridge.reload()
        return f'Saved and activated • {len(db.messages)} messages'

    def upload(self,kind):
        filters={'log':'CAN log (*.log)','track':'GNSS (*.csv *.gpx)','dbc':'DBC (*.dbc)'}
        name=QFileDialog.getOpenFileName(None,'Import '+kind,str(self.lab.root),filters[kind])[0]
        if not name:
            return {}
        src=Path(name)
        if kind=='dbc':
            return dict(text=src.read_bytes().decode('cp1252'),status='Draft imported. Validate and save to activate.')
        path=self.lab.root
        if kind=='track':
            read_track(src)
            path=path/'tracks'
            path.mkdir(exist_ok=True)
        dest=path/src.name
        if dest.exists() or (kind=='log' and dest.with_suffix('.jsonl').exists()):
            raise ValueError('This filename already exists in the project')
        if kind=='log':
            from capture import frames
            if next(frames(src),None) is None:
                raise ValueError('No timestamped candump frames found')
        shutil.copyfile(src,dest)
        if kind=='log':
            side=src.with_suffix('.jsonl')
            if side.exists():
                shutil.copyfile(side,dest.with_suffix('.jsonl'))
            else:
                dest.with_suffix('.jsonl').write_text('')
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
