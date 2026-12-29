# CANlab 0.5.0 | Capture metadata, coach sequences and offline discovery
import bisect, collections, json, math, statistics, time

FIELDS = {
 'Vehicle':[], 'Activity':['Drive','Static','Hybrid'],
 'Ignition':['Off','ACC','Run','Cranking','Running'],
 'Fuel %':16,'Range mi':0,'Odometer mi':0,'Ambient °F':0,
 'Coolant °F':100,'Oil °F':100,'Oil psi':100,
 'Cold start':['Yes','No'],'Idle rpm':0,'Parking brake':['Applied','Released'],
 'Steering °':0,'Battery V':0,'Gear':['P','R','N','D','M','1','2','3','4','5','6'],
 'Brake %':0,'Accelerator %':0,'Runtime s':0,'Off time min':0,
 'Lighting':'Parking,Low,High,DRL,Fog,Left,Right,Hazards',
 'Climate':'Power,AC,Auto,Recirc,Defrost,Face,Feet','Setpoint °F':0,'Fan speed':0,
 'Occupied':'FL,FR,RL,RR','Belts fastened':'FL,FR,RL,RR',
 'Equipment':[], 'Notes':[], 'Photo path':[]}
for corner in ('FL','FR','RL','RR'):
    FIELDS['Tire '+corner+' psi']=0
    FIELDS['Door '+corner]=['Closed','Open']
    FIELDS['Window '+corner+' %']=100
FIELDS['Hood']=FIELDS['Trunk / tailgate']=['Closed','Open']

# Log details page groups. Every field belongs to exactly one section.
SECTIONS=[
 ['Session',['Vehicle','Activity','Cold start','Equipment','Notes','Photo path']],
 ['Engine',['Ignition','Idle rpm','Runtime s','Off time min','Coolant °F','Oil °F','Oil psi','Battery V','Ambient °F']],
 ['Fuel & distance',['Fuel %','Range mi','Odometer mi']],
 ['Driver controls',['Gear','Parking brake','Steering °','Brake %','Accelerator %']],
 ['Body & tires',[kind+' '+c+unit for kind,unit in (('Tire',' psi'),('Door',''),('Window',' %')) for c in ('FL','FR','RL','RR')]
   +['Hood','Trunk / tailgate','Occupied','Belts fastened']],
 ['Climate & lights',['Climate','Setpoint °F','Fan speed','Lighting']]]

PRESETS={'Signature':'1 2 3 H 3 2 1 H','Momentary':'1 1 1','Toggle':'1 1 1 1',
 'Long press':'H H','Double tap':'2 2','Analog sweep':'Up Down Up Down',
 'Stepped':'25 50 75 100 75 50 25 0','Steering':'Left Center Right Center',
 'Door':'Open Close Open Close','Ignition':'ACC Run Off','Cold start':'Start Idle','Custom':''}

def sequence(pattern,prep,rest,hold):
    targets={'Left':-1,'Right':1,'Center':0,'Open':1,'Close':0,'Up':1,'Down':0,
             'ACC':1,'Run':2,'Off':0,'Start':1,'Idle':1}
    steps=[['BASELINE',5,0]]
    for word in pattern.split():
        if word not in set(' '.join(PRESETS.values()).split()):
            raise ValueError('Unknown step '+word)
        steps.append(['READY · '+word,prep,0])
        if word in ('1','2','3','H'):
            for i in range(1 if word=='H' else int(word)):
                steps.extend([['HOLD' if word=='H' else 'PRESS',hold if word=='H' else .5,1],
                              ['RELEASE',.5,0]])
        else:
            steps.append([word.upper(),hold,int(word) if word.isdigit() else targets[word]])
        steps.append(['REST',rest,steps[-1][2]])
    if len(steps)==1:
        raise ValueError('Enter a sequence')
    return steps+[['BASELINE',5,0]]

def write_event(stream,kind,**data):
    stream.write(json.dumps(dict(t=time.time(),kind=kind,**data),allow_nan=False)+'\n')
    stream.flush()

def events(path):
    with path.open() as f:
        for line in f:
            try:
                yield json.loads(line)
            except ValueError:
                continue

def frames(path):
    with path.with_suffix('.log').open() as f:
        for line in f:
            try:
                stamp,channel,msg=line.split()
                key,payload=msg.split('#',1)
                if channel in ('A','B'):
                    key=channel+':'+key
                if payload.startswith('#'):
                    payload=payload[2:]
                yield float(stamp[1:-1]),key,bytes.fromhex(payload)
            except ValueError:
                continue

def columns(rows):
    size=min(map(len,rows))
    for i,c in enumerate(zip(*rows)):
        if min(c)!=max(c):
            yield f'B{i}',c
            if min(c)<128<=max(c):
                yield f'B{i} signed8',[x-256 if x>=128 else x for x in c]
            for bit in range(8):
                yield f'B{i}.{bit}',[(x>>bit)&1 for x in c]
        if i+1<size:
            for order,label in [('little','LE'),('big','BE')]:
                vals=[int.from_bytes(r[i:i+2],order) for r in rows]
                if min(vals)==max(vals):
                    continue
                yield f'B{i} {order}16',vals
                if min(vals)<32768<=max(vals):
                    yield f'B{i} signed{label}16',[x-65536 if x>=32768 else x for x in vals]

def rank(groups,minimum=20):
    hits=[]
    for key,(rows,refs) in groups.items():
        n=len(rows)
        if n<minimum:
            continue
        norms=[]
        for label,ref in refs.items():
            avg=sum(ref)/n
            v=[x-avg for x in ref]
            norms.append((label,v,math.sqrt(sum(x*x for x in v))))
        for field,c in columns(rows):
            avg=sum(c)/n
            std=math.sqrt(sum((x-avg)**2 for x in c))
            if not std:
                continue
            best=0
            for label,v,norm in norms:
                if norm:
                    score=sum(a*b for a,b in zip(c,v))/(std*norm)
                    if abs(score)>abs(best):
                        best,match=score,label
            if abs(best)>=.35:
                noisy=n>20 and len(set(c))>.4*n and sum(a!=b for a,b in zip(c,c[1:]))>.9*n
                hits.append((abs(best),f'{key}   {field}    {best:+.1%}    {match}    n={n}'+('   • high churn' if noisy else '')))
    return [line for _,line in sorted(hits,reverse=True)[:100]]

def discover(path,run,source):
    history=[e for e in events(path) if e.get('run')==run]
    start=history[0]['t']
    end=history[-1]['t']
    points=[(e['t'],e['value']) for e in history if e['kind']==source and e.get('value') is not None]
    if not points:
        raise ValueError('No reference samples for this source')
    times,values=zip(*points)
    toggle=[0]
    for a,b in zip((0,)+values,values):
        toggle.append(toggle[-1]^int(b>0 and a<=0))
    binary=set_binary(values)
    samples=collections.defaultdict(dict)
    for t,key,data in frames(path):
        if start<=t<=end and data:
            samples[key][int((t-start)/max(.025,(end-start)/2000))]=(t,data)
    groups={}
    for key,series in samples.items():
        rows=[]
        refs=collections.defaultdict(list)
        for t,data in series.values():
            rows.append(data)
            for lag in (-200,-100,-50,0,50,100,200,350,500):
                j=bisect.bisect_right(times,t-lag/1000)
                refs[f'{lag:+} ms'].append(values[j-1] if j else 0)
                if binary:
                    refs[f'toggle {lag:+} ms'].append(toggle[j])
        groups[key]=rows,refs
    return rank(groups)

def set_binary(values):
    return all(v in (0,1) for v in values)

def compare(paths,attribute,vehicle,activity,phase="First"):
    groups=collections.defaultdict(lambda:([],{'across logs':[]}))
    scales=set()
    for path in paths:
        snapshots=[e for e in events(path) if e['kind']=='snapshot']
        first=snapshots[-1 if phase=='Last' else 0] if snapshots else None
        if not first:
            continue
        fields=first['fields']
        get=lambda k:fields.get(k,{}).get('value','')
        if vehicle and get('Vehicle')!=vehicle or activity and get('Activity')!=activity:
            continue
        try:
            value=float({'Yes':1,'No':0}.get(get(attribute),get(attribute)))
        except (TypeError,ValueError):
            continue
        if attribute in ('Coolant °F','Oil °F','Oil psi'):
            scales.add(fields[attribute]['source']=='Estimated')
            if len(scales)>1:
                raise ValueError('Mixed gauge estimates and physical readings. Narrow the filters.')
        rows=collections.defaultdict(list)
        for t,key,data in frames(path):
            if phase=='Last':
                if t>first['t']:
                    break
                if data:
                    rows.setdefault(key,collections.deque(maxlen=50)).append(data)
            elif t>=first['t'] and data and len(rows[key])<50:
                rows[key].append(data)
        for key,series in rows.items():
            groups[key][0].append(bytes(statistics.median_low(c) for c in zip(*series)))
            groups[key][1]['across logs'].append(value)
    return rank(groups,3)
