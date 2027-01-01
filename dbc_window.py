# CANlab 0.6.5 | DBC editing logic and the controller behind the editor page
import json
import math
import re
from pathlib import Path
import cantools
from cantools.database.can import Message, Signal, Node
from cantools.database.conversion import BaseConversion
from PyQt6.QtCore import QObject, pyqtSignal, pyqtSlot
from PyQt6.QtWidgets import QFileDialog
from analysis_tools import candidate_fields

COLORS=['#95c8ef','#ffd48b','#8ee3bd','#d0b1ec','#fcaba2','#eee486','#a7dce1','#efafd4']


def load(text):
    return cantools.database.load_string(text,'dbc',strict=True) if text.strip() else cantools.database.Database()


def bits(signal):
    n=signal.start
    for _ in range(signal.length):
        yield n
        n=n+1 if signal.byte_order=='little_endian' else n-1 if n%8 else n+15


def number(value):
    if not value.strip():
        return None
    result=float(value)
    if not math.isfinite(result):
        raise ValueError('Expected a finite number')
    return result


def identifier(name):
    if not re.fullmatch('[A-Za-z_][A-Za-z_0-9]{0,31}',name):
        raise ValueError('Use 1–32 letters, numbers or underscores. Start with a letter or underscore.')
    return name


def fmt(value):
    return '' if value is None else str(value)


def properties(db,kind,mi,si,values):
    name=identifier(values['Name'])
    if kind=='node':
        if any(n.name==name and i!=si for i,n in enumerate(db.nodes)):
            raise ValueError('Node already exists')
        if si<0:
            db.nodes.append(Node(name))
            obj=db.nodes[-1]
        else:
            obj=db.nodes[si]
            for m in db.messages:
                for refs in [m.senders]+[s.receivers for s in m.signals]:
                    refs[:]=[name if ref==obj.name else ref for ref in refs]
            obj.name=name
    elif kind=='message':
        fid=int(values['ID'],0)
        ext=values['Type'].endswith('Extended')
        dlc=int(values['DLC'])
        fd='FD' in values['Type']
        if not 0<=fid<(1<<(29 if ext else 11)) or dlc not in (list(range(9))+([12,16,20,24,32,48,64] if fd else [])):
            raise ValueError('Invalid CAN identifier or payload length for selected frame type')
        if any(i!=mi and (m.name==name or (m.frame_id,m.is_extended_frame)==(fid,ext)) for i,m in enumerate(db.messages)):
            raise ValueError('Duplicate message name or CAN ID')
        if mi<0:
            obj=Message(fid,name,dlc,[],is_extended_frame=ext,is_fd=fd)
            db.messages.append(obj)
        else:
            obj=db.messages[mi]
            obj.name=name
            obj.frame_id=fid
            obj.is_extended_frame=ext
            obj.is_fd=fd
            obj.length=dlc
        obj.cycle_time=int(values['Cycle time (ms)']) if values['Cycle time (ms)'] else None
        if obj.cycle_time is not None and obj.cycle_time<0:
            raise ValueError('Negative cycle time')
        obj.senders[:]=values['Transmitters'].replace(',',' ').split()
    else:
        msg=db.messages[mi]
        if any(s.name==name and i!=si for i,s in enumerate(msg.signals)):
            raise ValueError('Duplicate signal name')
        length=int(values['Length (bit)'])
        start=int(values['Start bit'])
        scale=number(values['Factor'])
        offset=number(values['Offset'])
        if not 1<=length<=64 or not 0<=start<msg.length*8 or not scale or offset is None:
            raise ValueError('Check bit range, nonzero factor and offset')
        if si<0:
            obj=Signal(name,start,length)
            msg.signals.append(obj)
        else:
            obj=msg.signals[si]
            if obj.is_multiplexer:
                for other in msg.signals:
                    if other.multiplexer_signal==obj.name:
                        other.multiplexer_signal=name
            for group in msg.signal_groups or []:
                group.signal_names[:]=[name if n==obj.name else n for n in group.signal_names]
        if 'Multiplexing' in values:
            role = values['Multiplexing']
            if obj.is_multiplexer and role != 'Selector' and any(
                    signal.multiplexer_signal == name for signal in msg.signals):
                raise ValueError('Reassign dependent signals before removing their selector')
            obj.is_multiplexer = role == 'Selector'
            obj.multiplexer_signal = None
            obj.multiplexer_ids = None
            if role not in ('None', 'Selector'):
                selector = next((signal for signal in msg.signals
                                 if signal.name == role and signal.is_multiplexer and signal is not obj), None)
                if selector is None:
                    raise ValueError('Choose a valid multiplex selector')
                ids = sorted({int(value, 0) for value in values['Mux values'].replace(',', ' ').split()})
                if not ids or min(ids) < 0 or max(ids) >= 1 << selector.length:
                    raise ValueError('Enter selector values within the selector bit range')
                obj.multiplexer_signal = selector.name
                obj.multiplexer_ids = ids
        obj.name=name
        obj.start=start
        obj.length=length
        obj.byte_order='little_endian' if values['Byte order']=='Intel' else 'big_endian'
        obj.is_signed=values['Value type']=='Signed'
        floating=values['Value type']=='Float'
        if floating and length not in (32,64):
            raise ValueError('Float requires 32 or 64 bits')
        choices={}
        for line in values['Value descriptions'].splitlines():
            if line.strip():
                key,label=line.split('=',1)
                choices[int(key.strip(),0)]=label.strip()
        if not obj.choices or {k:str(v) for k,v in obj.choices.items()}!=choices:
            obj.conversion=BaseConversion.factory(scale,offset,choices or None,floating)
        else:
            obj.conversion=BaseConversion.factory(scale,offset,obj.choices,floating)
        obj.minimum=number(values['Minimum'])
        obj.maximum=number(values['Maximum'])
        if obj.minimum is not None and obj.maximum is not None and obj.minimum>obj.maximum:
            raise ValueError('Minimum exceeds maximum')
        obj.unit=values['Unit']
        obj.receivers[:]=values['Receivers'].replace(',',' ').split()
        msg.refresh(strict=True)
    if obj.comment!=values['Comment']:
        obj.comment=values['Comment'] or None
    if kind!='node':
        refs=obj.senders if kind=='message' else obj.receivers
        for node in refs:
            if node not in [n.name for n in db.nodes]:
                db.nodes.append(Node(identifier(node)))
    db.refresh()
    result=db.as_dbc_string()
    load(result)
    return result


def ident_hex(m):
    return format(m.frame_id,'08X' if m.is_extended_frame else '03X')


def label_id(msg,as_hex):
    return '0x'+ident_hex(msg) if as_hex else str(msg.frame_id)


def bit_layout(msg):
    cells=[dict(bit=n,text=str(n),names=[],color='') for n in range(msg.length*8)]
    for i,sig in enumerate(msg.signals):
        for j,n in enumerate(bits(sig)):
            if not 0<=n<len(cells):
                continue
            cell=cells[n]
            label='Bit' if sig.length==1 else 'LSB' if sig.byte_order=='little_endian' else 'MSB'
            name=sig.name+'\n' if j==0 or n%8==(0 if sig.byte_order=='little_endian' else 7) else ''
            cell['text']=name+(label+' ' if j==0 else '')+str(n)
            cell['names'].append(sig.name)
            cell['color']=COLORS[i%len(COLORS)]
            if len(cell['names'])>1:
                cell['text']='Mux × '+str(len(cell['names']))
    # Screen order: one row per byte, bit 7 on the left.
    return [cells[byte*8+bit] for byte in range(msg.length) for bit in range(7,-1,-1)]


def form(db,kind,mi=-1,si=-1,preset=None):
    """Everything the properties dialog shows for one object."""
    msg=db.messages[mi] if mi>=0 else None
    obj=(msg if kind=='message' else db.nodes[si] if kind=='node' and si>=0
         else msg.signals[si] if kind=='signal' and si>=0 else None)
    fields,info,signals=[],[],[]
    def field(label,value,options=None,tab='Definition',multiline=False,readonly=False):
        fields.append(dict(label=label,value=fmt(value),options=options or [],tab=tab,
                           multiline=multiline,readonly=readonly))
    def notes(label,value,readonly=False):
        field(label,value,tab=label,multiline=True,readonly=readonly)
    field('Name',obj.name if obj else '')
    extra={}
    if kind=='message':
        types=['CAN Standard','CAN Extended','CAN FD Standard','CAN FD Extended']
        field('Type',types[(2*msg.is_fd+msg.is_extended_frame) if msg else 0],types)
        field('ID',hex(msg.frame_id) if msg else '0x0')
        field('DLC',msg.length if msg else 8)
        field('Cycle time (ms)',msg.cycle_time if msg else '')
        notes('Transmitters',', '.join(msg.senders) if msg else '')
        if msg:
            signals=[dict(index=j,name=s.name,start=s.start,length=s.length,
                          order='Intel' if s.byte_order=='little_endian' else 'Motorola',
                          unit=fmt(s.unit),color=COLORS[j%len(COLORS)],bits=list(bits(s)))
                     for j,s in enumerate(msg.signals)]
            notes('Receivers','\n'.join(sorted(msg.receivers)),True)
            extra=dict(layout=bit_layout(msg))
    if kind=='signal':
        p=preset or {}
        info.append(['Message',msg.name+'   •   '+hex(msg.frame_id)])
        selectors = [s.name for s in msg.signals if s.is_multiplexer and s is not obj]
        role = 'Selector' if obj and obj.is_multiplexer else (obj.multiplexer_signal if obj else None)
        field('Multiplexing', role or 'None', ['None', 'Selector'] + selectors)
        field('Mux values', ', '.join(map(str, obj.multiplexer_ids or [])) if obj else '')
        field('Start bit',obj.start if obj else p.get('start',0))
        field('Length (bit)',obj.length if obj else p.get('length',8))
        big=obj.byte_order=='big_endian' if obj else p.get('big')
        field('Byte order','Motorola' if big else 'Intel',['Intel','Motorola'])
        signed=obj.is_signed if obj else p.get('signed')
        field('Value type','Float' if obj and obj.is_float else 'Signed' if signed else 'Unsigned',['Unsigned','Signed','Float'])
        for label,attr,default in [('Factor','scale',1),('Offset','offset',0),('Minimum','minimum',''),('Maximum','maximum',''),('Unit','unit','')]:
            field(label,getattr(obj,attr,default))
        notes('Receivers',', '.join(obj.receivers) if obj else '')
        notes('Value descriptions','\n'.join(f'{k} = {v}' for k,v in (obj.choices or {}).items()) if obj else '')
    attributes=[[key,fmt(a.value)] for key,a in obj.dbc.attributes.items()] if obj and obj.dbc else []
    notes('Comment',obj.comment if obj else '')
    return dict(kind=kind,mi=mi,si=si,title=kind.title()+'   •   '+(obj.name if obj else 'New '+kind),
                fields=fields,info=info,signals=signals,attributes=attributes,**extra)


def limits(values):
    n=int(values['Length (bit)'])
    if not 1<=n<=64 or values['Value type']=='Float':
        raise ValueError('Select a 1–64 bit integer')
    low=-(1<<(n-1)) if values['Value type']=='Signed' else 0
    scale,offset=float(values['Factor']),float(values['Offset'])
    low,high=sorted((low*scale+offset,(low+(1<<n)-1)*scale+offset))
    return str(low),str(high)


def remove(db,kind,mi,si):
    if kind=='node':
        node=db.nodes[si]
        if any(node.name in m.senders or node.name in m.receivers for m in db.messages):
            raise ValueError('Remove the node from its messages and signals first.')
        db.nodes.pop(si)
    elif kind=='message':
        db.messages.pop(mi)
    elif kind=='signal':
        msg=db.messages[mi]
        signal = msg.signals[si]
        if any(s.multiplexer_signal == signal.name for s in msg.signals):
            raise ValueError('Remove or reassign dependent signals first')
        if any(signal.name in group.signal_names for group in msg.signal_groups or []):
            raise ValueError('Remove the signal from its group first')
        msg.signals.pop(si)
        msg.refresh()
    else:
        raise ValueError('Select a message, signal or node')
    db.refresh()
    return db.as_dbc_string()


def tree(db,project,as_hex):
    out=[]
    def add(key,label,parent='',mi=-1,si=-1,kind=None):
        ident=f'{kind or key}:{mi}:{si}'
        out.append(dict(id=ident,parent=parent,label=label,kind=kind or key,mi=mi,si=si))
        return ident
    net=add('net','Networks')
    add('network',project,net)
    nodes=add('nodes','Network nodes')
    for i,node in enumerate(db.nodes):
        n=add('node',node.name,nodes,si=i)
        for label,kind in [('Tx Messages','tx'),('Rx Messages','rx'),('Mapped Tx Signals','txsig'),('Mapped Rx Signals','rxsig')]:
            add(kind,label,n,si=i)
    messages=add('messages','Messages')
    for i,m in enumerate(db.messages):
        entry=add('message',f'{m.name} ({label_id(m,as_hex)})',messages,mi=i)
        for j,s in enumerate(m.signals):
            add('signal',s.name,entry,i,j)
    signals=add('signals','Signals')
    for i,m in enumerate(db.messages):
        for j,s in enumerate(m.signals):
            add('global',s.name,signals,i,j)
    add('values','Value tables')
    add('attrs','Attribute definitions')
    for item in out:
        item['children']=any(other['parent']==item['id'] for other in out)
    return out


def table(db,project,kind,mi,si,as_hex):
    rows=[]
    def add(cells,ref=None):
        rows.append(dict(cells=[fmt(c) for c in cells],kind=ref[0] if ref else '',
                         mi=ref[1] if ref else -1,si=ref[2] if ref else -1))
    if kind.startswith('node'):
        columns=['Network node','Tx messages','Rx messages','Comment']
        for j,n in enumerate(db.nodes):
            if si<0 or si==j:
                add([n.name,sum(n.name in m.senders for m in db.messages),
                     sum(n.name in m.receivers for m in db.messages),n.comment],('node',-1,j))
    elif kind=='attrs':
        columns=['Name','Object type','Type','Default']
        for name,a in (db.dbc.attribute_definitions.items() if db.dbc else []):
            add([name,a.kind,a.type_name,a.default_value])
    elif kind=='values':
        columns=['Table','Value','Description']
        for name,values in (db.dbc.value_tables.items() if db.dbc else []):
            for value,description in values.items():
                add([name,value,description])
    elif kind in ('net','network'):
        columns=['Network','Nodes','Messages','Signals']
        add([project,len(db.nodes),len(db.messages),sum(len(m.signals) for m in db.messages)])
    else:
        by_message=kind in ('messages','tx','rx')
        columns=(['Message','ID','DLC','Type','Cycle (ms)','Transmitter','Signals','Comment'] if by_message else
                 ['Signal','Message','Start bit','Length','Byte order','Value type','Factor','Offset','Min','Max','Unit','Receivers','Comment'])
        node=db.nodes[si].name if kind in ('tx','rx','txsig','rxsig') else None
        for i,m in enumerate(db.messages):
            if mi>=0 and i!=mi:
                continue
            if kind.startswith('tx') and node not in m.senders or kind.startswith('rx') and node not in m.receivers:
                continue
            if by_message:
                add([m.name,label_id(m,as_hex),m.length,('FD ' if m.is_fd else '')+('Extended' if m.is_extended_frame else 'Standard'),
                     m.cycle_time,', '.join(m.senders),len(m.signals),m.comment],('message',i,-1))
                continue
            for j,s in enumerate(m.signals):
                if kind in ('signal','global') and j!=si or kind=='rxsig' and node not in s.receivers:
                    continue
                add([s.name,m.name,s.start,s.length,'Intel' if s.byte_order=='little_endian' else 'Motorola',
                     'Float' if s.is_float else 'Signed' if s.is_signed else 'Unsigned',s.scale,s.offset,
                     s.minimum,s.maximum,s.unit,', '.join(s.receivers),s.comment],('signal',i,j))
    return dict(columns=columns,rows=rows)


class Editor(QObject):
    """Holds the DBC draft of the active project until it is saved or discarded."""
    changed=pyqtSignal()

    def __init__(self,projects):
        super().__init__()
        self.projects=projects
        self.project=None
        self.path=None
        self.text=self.saved=''
        self.db=load('')
        self.undo_stack,self.redo_stack=[],[]

    @property
    def dirty(self):
        return self.text!=self.saved

    def open(self):
        """Read the project database again unless there is a draft to keep."""
        path = self.projects.db_path()
        if self.dirty:
            if path != self.path:
                raise ValueError('Save or discard the DBC editor draft first')
            return {}
        text=self.projects.read_db()
        if text!=self.text or self.path!=path:
            self.undo_stack,self.redo_stack=[],[]
        self.project=self.projects.current
        self.path=path
        self.text=self.saved=text
        try:
            self.db=load(text)
        except Exception as exc:
            self.db=load('')
            return dict(invalid=str(exc))
        return {}

    def apply(self,text):
        db=load(text)
        self.undo_stack=(self.undo_stack+[self.text])[-30:]
        self.redo_stack.clear()
        self.text,self.db=text,db

    def history(self,redo):
        source,dest=(self.redo_stack,self.undo_stack) if redo else (self.undo_stack,self.redo_stack)
        if source:
            db=load(source[-1])
            dest.append(self.text)
            self.text,self.db=source.pop(),db

    def save(self):
        if self.path != self.projects.db_path():
            raise ValueError('Open the current database before saving')
        status=self.projects.save_db(self.text)
        self.saved=self.text
        return status

    def run(self,action,d):
        if action=='open':
            if d:
                self.projects.select_channel(d)
            return self.open()
        if action=='view':
            key=(d['kind'],d['mi'],d['si'])
            # A deleted or undone object falls back to the message list.
            if (key[1]>=len(self.db.messages) or
                    key[0] in ('signal','global') and key[2]>=len(self.db.messages[key[1]].signals) or
                    key[0] in ('node','tx','rx','txsig','rxsig') and key[2]>=len(self.db.nodes)):
                key=('messages',-1,-1)
            return dict(project=self.project or self.projects.current, dirty=self.dirty,
                        vehicle=self.projects.vehicle, channel=self.projects.channel,
                        filename=self.projects.db_path().name,
                        canUndo=bool(self.undo_stack),canRedo=bool(self.redo_stack),
                        kind=key[0],mi=key[1],si=key[2],
                        tree=tree(self.db,self.project,d['hex']),
                        table=table(self.db,self.project,*key,d['hex']),
                        summary=f'{len(self.db.messages)} messages  •  {sum(len(m.signals) for m in self.db.messages)} signals')
        if action=='sample':
            msg = self.db.messages[d]
            key = self.projects.channel + ':' + ident_hex(msg)
            bridge = self.projects.bridge
            source = bridge.frozen or self.projects.lab.bus
            with source.lock:
                data = source.latest.get(key)
            if data is None:
                return dict(status='No frame for ' + key, readings={})
            decoded = msg.decode(data)
            return dict(status=key + '   ·   ' + data.hex(' ').upper(),
                        readings={name: str(value) for name, value in decoded.items()})
        if action=='form':
            return form(self.db,d['kind'],d['mi'],d['si'],d.get('preset'))
        if action=='commit':
            kind,mi,si=d['kind'],d['mi'],d['si']
            self.apply(properties(load(self.text),kind,mi,si,d['values']))
            if kind=='message' and mi<0:
                mi=len(self.db.messages)-1
            return dict(mi=mi)
        if action=='limits':
            low,high=limits(d)
            return dict(minimum=low,maximum=high)
        if action=='remove':
            self.apply(remove(load(self.text),d['kind'],d['mi'],d['si']))
            return dict(status='Removed from the draft')
        if action=='history':
            self.history(d)
            return {}
        if action=='source':
            return dict(text=self.text)
        if action=='replace':
            self.apply(d)
            return {}
        if action=='import':
            path=QFileDialog.getOpenFileName(None,'Import DBC into current project',str(self.projects.lab.root),'Database (*.dbc)')[0]
            if path:
                self.apply(Path(path).read_text(encoding='cp1252').replace('\r\n','\n'))
                return dict(status='Draft imported. Save to activate.')
            return {}
        if action=='export':
            path=QFileDialog.getSaveFileName(None,'Export DBC','export.dbc','Database (*.dbc)')[0]
            if not path:
                return {}
            if Path(path).resolve()==self.projects.db_path().resolve():
                return dict(status=self.save())
            if Path(path).resolve() in [self.projects.db_path(ch).resolve() for ch in 'AB']:
                raise ValueError('Select the other channel before saving its database')
            Path(path).write_bytes(self.text.encode('cp1252'))
            return dict(status='Exported '+Path(path).name)
        if action=='save':
            return dict(status=self.save())
        if action=='discard':
            self.text=self.saved
            return self.open()
        if action=='locate':
            ident = d.split(':')[-1]
            mi = next((i for i,m in enumerate(self.db.messages) if ident_hex(m)==ident), -1)
            return dict(mi=mi, ident=ident)
        if action=='duplicate':
            import copy
            source = self.db.messages[d['mi']]
            db = load(self.text)
            if d['kind'] == 'message':
                obj = copy.deepcopy(source)
                used = {m.frame_id for m in db.messages if m.is_extended_frame == obj.is_extended_frame}
                limit = 1 << (29 if obj.is_extended_frame else 11)
                new_id = next((n for n in range(obj.frame_id + 1, limit) if n not in used), None)
                if new_id is None:
                    new_id = next((n for n in range(obj.frame_id) if n not in used), None)
                if new_id is None:
                    raise ValueError('No free IDs')
                obj.frame_id = new_id
                names = {m.name for m in db.messages}
                db.messages.append(obj)
            else:
                msg = db.messages[d['mi']]
                obj = copy.deepcopy(source.signals[d['si']])
                if obj.is_multiplexer:
                    raise ValueError('Select a data signal to duplicate')
                names = {s.name for s in msg.signals}
                occupied = {bit for sig in msg.signals for bit in bits(sig)}
                for start in range(msg.length * 8):
                    obj.start = start
                    positions = list(bits(obj))
                    if max(positions) < msg.length * 8 and not occupied.intersection(positions):
                        break
                else:
                    raise ValueError('No free bits for a copy')
                msg.signals.append(obj)
            suffix = 1
            while True:
                tail = '_copy' + str(suffix)
                name = obj.name[:32-len(tail)] + tail
                if name not in names:
                    break
                suffix += 1
            obj.name = name
            db.refresh()
            self.apply(db.as_dbc_string())
            return dict(status='Duplicated as ' + name)
        if action=='candidate':
            if isinstance(d,dict):
                fields=dict(d,ident=d['ident'].split(':')[-1])
            else:
                fields=candidate_fields(d)
            mi=next((i for i,m in enumerate(self.db.messages) if ident_hex(m)==fields['ident']),-1)
            return dict(mi=mi,preset=fields,ident=fields['ident'])
        raise ValueError('Unknown operation')

    @pyqtSlot(result=bool)
    def unsaved(self):
        return self.dirty

    @pyqtSlot(str,str,result='QVariantMap')
    def execute(self,action,payload):
        try:
            result=self.run(action,json.loads(payload))
        except Exception as exc:
            result=dict(error=str(exc))
        if action not in ('view','form','limits','source','candidate','sample','locate'):
            self.changed.emit()
        return result
