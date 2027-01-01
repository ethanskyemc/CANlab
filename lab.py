# CANlab 0.5.0 | Qt bridge for capture and review
import json, threading, time, datetime, re
from PyQt6.QtCore import QObject, pyqtSlot
from capture import FIELDS, PRESETS, SECTIONS, sequence, events, write_event, discover, compare

class Lab(QObject):
    @pyqtSlot()
    def beep(self):
        from PyQt6.QtWidgets import QApplication
        QApplication.beep()

    def __init__(self,root,bus,bridge):
        super().__init__()
        self.root,self.bus,self.bridge=root,bus,bridge
        self.stream=self.run=None
        self.fields={}
        self.output=[]
        self.busy=False
        self.config=root/'profiles.json'
        try:
            self.profiles=json.loads(self.config.read_text())
        except (OSError,ValueError):
            self.profiles={}

    @pyqtSlot(result='QVariantMap')
    def setup(self):
        return dict(order=list(FIELDS),fields=FIELDS,presets=PRESETS,sections=SECTIONS,profiles=self.profiles)

    @pyqtSlot(str,result='QVariantMap')
    def vehicle(self,payload):
        from vin import VehicleDialog
        dialog=VehicleDialog(json.loads(payload))
        return dialog.attrs if dialog.exec() else {}

    @pyqtSlot(str,result=str)
    def profile(self,payload):
        try:
            data=json.loads(payload)
            name=data['Vehicle']['value'].strip()
            if not name:
                return 'Enter a vehicle'
            old=self.profiles.get(name,{}).get('VIN',{}).get('value')
            if old and old != data.get('VIN',{}).get('value'):
                return 'Name already used for another VIN. Choose a different name.'
            updated={**self.profiles,name:data}
            tmp=self.config.with_suffix('.tmp')
            tmp.write_text(json.dumps(updated))
            tmp.replace(self.config)
            self.profiles=updated
            return 'Profile saved'
        except Exception as e:
            return 'Enter a vehicle' if isinstance(e,KeyError) else str(e)

    @pyqtSlot(str,result=str)
    def snapshot(self,payload):
        try:
            fields=json.loads(payload)
            private=fields.pop('VIN',{})
            if private.get('value') and private['value'] in fields.get('Vehicle',{}).get('value','').upper():
                return 'Remove the VIN from the vehicle name before recording'
            self.fields=fields
            if self.stream:
                write_event(self.stream,'snapshot',fields={**self.measured(),**self.fields})
                return 'Snapshot saved'
            return 'Ready for next recording'
        except Exception as e:
            return str(e)

    @pyqtSlot(result='QVariantMap')
    def measured(self):
        out={}
        with self.bus.lock:
            frames=self.bus.latest.copy()
            recent={k:q[-1] for k,q in self.bus.rate.items() if q}
        if getattr(self.bus,'name','Demo')=='Demo':
            return out
        for key,d in frames.items():
            if time.monotonic()-recent.get(key,0)>3:
                continue
            decoder = self.bridge.decoder(key) if hasattr(self.bridge, 'decoder') else self.bridge.db
            key=key.split(":")[-1]
            if 0x7e8<=int(key,16)<=0x7ef and len(d)>=4 and d[1]==65 and d[2]==47:
                out['Fuel %']=dict(value=round(100*d[3]/255,2),source='OBD '+key)
            if decoder:
                try:
                    msg=decoder.get_message_by_frame_id(int(key,16) | (0x80000000 if len(key)==8 else 0))
                    if msg.is_extended_frame!=(len(key)==8):
                        continue
                    for name,x in msg.decode(d,decode_choices=False).items():
                        unit=(msg.get_signal_by_name(name).unit or '').lower()
                        field={'fuellevel':'Fuel %','engineruntime':'Runtime s','odometer':'Odometer mi',
                               'ambienttemperature':'Ambient °F','enginecoolanttemperature':'Coolant °F',
                               'engineoiltemperature':'Oil °F','engineoilpressure':'Oil psi',
                               'steeringwheelangle':'Steering °','batteryvoltage':'Battery V'}.get(re.sub('[^a-z]','',name.lower()))
                        if not field:
                            continue
                        if field.endswith('°F') and unit in ('°c','degc','c'):
                            x=x*1.8+32
                        elif field.endswith(' mi') and unit=='km':
                            x/=1.609344
                        elif unit!=field.split()[-1].lower():
                            continue
                        out[field]=dict(value=round(x,3),source='DBC '+name)
                except Exception:
                    continue
        return out

    @pyqtSlot(result=str)
    def flag(self):
        if not self.stream:
            return 'Start recording first'
        write_event(self.stream,'mark')
        return 'Marked'

    def record(self):
        b=self.bus
        try:
            if self.stream:
                self.finish()
                with b.lock:
                    f,b.file=b.file,None
                try:
                    f.close()
                finally:
                    stream,self.stream=self.stream,None
                    stream.close()
                return 'Saved in ~/CANlabData'
            if b.error:
                return b.error
            path=self.root/(b.name+datetime.datetime.now().strftime('-%Y%m%d-%H%M%S-%f.log'))
            with path.with_suffix('.jsonl').open('x') as init:
                write_event(init,'snapshot',channels=b.config,fields={**self.measured(),**self.fields})
            self.stream=path.with_suffix('.jsonl').open('a')
            try:
                with b.lock:
                    b.file=path.open('x')
            except Exception:
                self.stream.close()
                self.stream=None
                raise
            self.fields={}
            return path.name
        except Exception as e:
            return str(e)

    @pyqtSlot(str,float,float,float,result='QVariantMap')
    def preview(self,pattern,prep,rest,hold):
        try:
            steps=sequence(pattern,prep,rest,hold)
            return dict(count=len(steps),seconds=sum(step[1] for step in steps))
        except ValueError as e:
            return dict(error=str(e))

    @pyqtSlot(str,str,str,float,float,float,result='QVariantMap')
    def begin(self,name,mode,pattern,prep,rest,hold):
        try:
            if not self.stream or self.run:
                raise ValueError('Start recording first')
            steps=sequence(pattern,prep,rest,hold) if mode=='Guided' else []
            run=str(time.time_ns())
            write_event(self.stream,'begin',run=run,name=name,mode=mode,steps=steps)
            self.run=run
            return dict(steps=steps)
        except Exception as e:
            return dict(error=str(e))

    @pyqtSlot(str,str,result=str)
    def mark(self,kind,payload):
        try:
            if self.run:
                data=json.loads(payload)
                write_event(self.stream,kind,run=self.run,**data)
                if self.bus.name=='Demo' and kind=='input':
                    self.bus.switch=bool(data['value'])
            return ''
        except Exception as e:
            return str(e)

    @pyqtSlot(result=str)
    def finish(self):
        err=self.mark('end','{}')
        self.run=None
        self.bus.switch=False
        return err

    def paths(self):
        return sorted((p for p in self.root.glob('*.jsonl') if p.with_suffix('.log').exists()),reverse=True)

    @pyqtSlot(result='QStringList')
    def logs(self):
        return [p.stem for p in self.paths() if not self.stream or str(p)!=self.stream.name]

    @pyqtSlot(str,result='QVariantMap')
    def review(self,stem):
        runs={}
        lines=[]
        rows=[]
        names=dict(snapshot='Details',begin='Experiment',end='Ended',input='Input',cue='Cue',review='Review')
        try:
            for e in events(next(p for p in self.paths() if p.stem==stem)):
                when=datetime.datetime.fromtimestamp(e['t']).strftime('%H:%M:%S.%f')[:-3]
                if e['kind']=='begin':
                    runs[e['run']]=when+'  '+e['name']+' / '+e['mode']
                if e['kind']=='snapshot':
                    lines.append(when+'  '+ '  ·  '.join(f"{k} {v['value']} ({v['source']})" for k,v in e['fields'].items()))
                else:
                    lines.append(f"{when}  {e['kind']}  {e.get('label',e.get('name',''))}  {e.get('value','')}")
                text=lines[-1][len(when):].strip()
                if e['kind']!='snapshot':
                    text=f"{e.get('label',e.get('name',''))}  {e.get('value','')}".strip()
                if e['kind']=='snapshot' and not text:
                    text='No details entered'
                rows.append(dict(time=when,kind=names.get(e['kind'],e['kind']),text=text))
        except Exception as e:
            lines.append(str(e))
            rows.append(dict(time='',kind='Error',text=str(e)))
        return dict(runs=runs,lines=lines,events=rows)

    @pyqtSlot(str,str,str,str,str,str,str)
    def analyze(self,stem,run,source,attribute,vehicle,activity,phase):
        if self.busy:
            return
        self.busy=True
        def worker():
            try:
                paths=[p for p in self.paths() if p.stem in allowed]
                hits=compare(paths,attribute,vehicle,activity,phase) if attribute else discover(next(p for p in paths if p.stem==stem),run,source)
                self.output=hits or ['No matches. Check reference variation and sample count.']
            except Exception as e:
                self.output=[str(e) or 'Select a recorded experiment']
            finally:
                self.busy=False
        allowed=set(self.logs())
        threading.Thread(target=worker,daemon=True).start()

    @pyqtSlot(result='QVariantList')
    def results(self):
        return [] if self.busy else self.output

    @pyqtSlot(str,str,str,str,result=str)
    def verify(self,stem,run,hit,status):
        try:
            path=next(p for p in self.paths() if p.stem==stem)
            with path.open('a') as stream:
                write_event(stream,'review',run=run,label=status+' '+hit)
            return 'Review saved'
        except Exception as e:
            return str(e)
