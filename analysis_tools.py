# CANlab 0.6.0 | Track import, speed matching and DBC candidate creation
import bisect
import collections
import csv
import datetime as dt
import math
import re
from xml.etree import ElementTree
from capture import frames, rank


def timestamp(value):
    try:
        n = float(value)
        return n/1000 if n > 1e11 else n
    except ValueError:
        value = dt.datetime.fromisoformat(value.replace('Z', '+00:00'))
        if value.tzinfo is None:
            raise ValueError('Include a time zone in ISO timestamps')
        return value.timestamp()


def raw_points(path):
    if path.suffix.lower()=='.gpx':
        for _, element in ElementTree.iterparse(path):
            if element.tag.split('}')[-1]=='trkpt':
                fields={e.tag.split('}')[-1]:e.text for e in element.iter()}
                yield (fields.get('time'),element.get('lat'),element.get('lon'),
                       float(fields['speed'])*3.6 if fields.get('speed') else None)
                element.clear()
    else:
        with path.open(encoding='utf-8-sig',newline='') as stream:
            for row in csv.DictReader(stream):
                d={k.strip().lower():v for k,v in row.items() if k}
                yield (d.get('timestamp') or d.get('time') or d.get('unix_ms'),
                       d.get('lat') or d.get('latitude'),d.get('lon') or d.get('longitude'),
                       d.get('speed_kmh') or d.get('speed_kph'))


def read_track(path):
    points=[]
    distance=0
    for stamp,lat,lon,speed in raw_points(path):
        if not stamp or not lat or not lon:
            raise ValueError('Track needs timestamp, latitude and longitude')
        t,x,y=timestamp(stamp),float(lat),float(lon)
        if not (math.isfinite(t) and -90<=x<=90 and -180<=y<=180):
            raise ValueError('Invalid GNSS fix')
        delta=0
        if points:
            last,a,b,_=points[-1]
            if t<=last:
                raise ValueError('Track timestamps must increase')
            h=math.sin(math.radians(x-a)/2)**2+math.cos(math.radians(a))*math.cos(math.radians(x))*math.sin(math.radians(y-b)/2)**2
            delta=12742*math.asin(math.sqrt(min(1,h)))
            distance+=delta
            if speed is None:
                speed=delta*3600/(t-last)
        v=float(speed or 0)
        if not math.isfinite(v) or v<0:
            raise ValueError('Invalid GNSS speed')
        points.append((t,x,y,v))
    if len(points)<2:
        raise ValueError('At least two fixes required')
    return points,distance


def speed_matches(log,points,offset):
    times=[p[0]+offset for p in points]
    matches=collections.defaultdict(dict)
    stride=max(1,len(times)//2000)
    for t,key,data in frames(log):
        if not data or t<times[0]-.5 or t>times[-1]+.5:
            continue
        idx=bisect.bisect_left(times,t)
        if idx and (idx==len(times) or t-times[idx-1]<times[idx]-t):
            idx-=1
        gap=abs(times[idx]-t)
        if idx%stride==0 and gap<=.5 and gap<matches[key].get(idx,(1,))[0]:
            matches[key][idx]=(gap,data)
    groups={key:([v[1] for v in rows.values()],{'GNSS km/h':[points[i][3] for i in rows]})
            for key,rows in matches.items() if rows}
    if not any(len(rows)>=20 for rows in matches.values()):
        raise ValueError('Need 20 matching fixes per ID within 0.5 s. Check timestamps and offset.')
    return rank(groups)


def candidate_fields(hit):
    m=re.match(r'(?:[AB]:)?([0-9A-F]{3}|[0-9A-F]{8})\s+B(\d+)(?:\.(\d)| (little16|big16|signed8|signedLE16|signedBE16))?\s+',hit)
    if not m:
        raise ValueError('Select a ranked signal')
    ident,byte,bit,kind=m.groups()
    kind=kind or ''
    big=kind in ('big16','signedBE16')
    return dict(ident=ident,start=int(byte)*8+(7 if big else int(bit or 0)),
                length=1 if bit else 16 if kind.endswith('16') else 8,
                big=big,signed=kind.startswith('signed'))


def add_signal(text,fields):
    import cantools
    from cantools.database.can import Message, Signal
    from cantools.database.conversion import BaseConversion
    name=fields['name'].strip()
    if not re.fullmatch('[A-Za-z_][A-Za-z_0-9]{0,31}',name):
        raise ValueError('Use a DBC identifier up to 32 characters')
    key=fields['ident'].upper().removeprefix('0X')
    if not re.fullmatch('[0-9A-F]{1,8}',key):
        raise ValueError('Enter a hexadecimal CAN ID')
    number=int(key,16)
    extended=len(key)==8 or number>2047
    db=cantools.database.load_string(text,'dbc') if text.strip() else cantools.database.Database()
    msg=next((x for x in db.messages if (x.frame_id,x.is_extended_frame)==(number,extended)),None)
    if msg is None:
        dlc=int(fields['dlc'])
        if dlc not in (*range(1,9),12,16,20,24,32,48,64):
            raise ValueError('Invalid frame length')
        msg=Message(number,'Frame_'+key,dlc,[],is_extended_frame=extended,is_fd=dlc>8)
        db.messages.append(msg)
    if msg.is_multiplexed() or any(s.name==name for s in msg.signals):
        raise ValueError('Use the text editor for multiplexing or existing signals')
    scale,offset=float(fields['scale']),float(fields['offset'])
    start,length=int(fields['start']),int(fields['length'])
    if not (0<=start<512 and 1<=length<=64 and math.isfinite(scale) and scale and math.isfinite(offset)):
        raise ValueError('Check start, length, scale and offset')
    if any(c in fields['unit'] for c in '"\n\r'):
        raise ValueError('Invalid unit')
    msg.signals.append(Signal(name,start,length,byte_order='big_endian' if fields['big'] else 'little_endian',
                              is_signed=fields['signed'],unit=fields['unit'],
                              conversion=BaseConversion.factory(scale=scale,offset=offset)))
    msg.refresh(strict=True)
    db.refresh()
    return db.as_dbc_string()
