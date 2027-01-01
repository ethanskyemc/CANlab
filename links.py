# CANlab 0.5.0 | SLCAN, WiCAN Pro monitoring and timed local candump playback
import re, socket, time, math
from pathlib import Path

def frame(key, payload):
    if not re.fullmatch(r'[0-9A-Fa-f]{3}|[0-9A-Fa-f]{8}',key):
        return
    if int(key,16) > (2047 if len(key)==3 else 0x1fffffff):
        return
    if re.fullmatch(r'R[0-8]?',payload):
        return key.upper(),b'','#'+payload
    if not re.fullmatch(r'(?:#[0-9A-Fa-f])?(?:[0-9a-fA-F]{2}){0,64}',payload):
        return
    fd=payload.startswith('#')
    if not fd and len(payload)>16:
        return
    return key.upper(),bytes.fromhex(payload[2:] if fd else payload),'#'+payload.upper()

def slcan(line):
    if not line or line[0] not in 'tTrR':
        return
    end=9 if line[0].isupper() else 4
    if len(line)<=end or line[end] not in '012345678':
        return
    remote=line[0].lower()=='r'
    size=0 if remote else int(line[end])*2
    body=line[end+1:]
    if len(body) not in (size,size+4) or not re.fullmatch('[a-fA-F0-9]*',body):
        return
    return frame(line[1:end],'R'+line[end] if remote else body[:size])

def gmlan(line):
    raw=''.join(line.split())
    if len(raw)>=8 and len(raw)%2==0:
        return frame(raw[:8],raw[8:])

def monitor(read,write,stop,emit,elm=False,init=False,sim=None,channel=None):
    buf=b''
    if elm:
        for command in ('ATE0','ATH1','VTSET_CAN E,01,0F,SW_CAN,3','ATCRA','ATCAF0'):
            write((command+'\r').encode())
            deadline=time.monotonic()+3
            while b'>' not in buf:
                if stop.is_set():
                    return
                if time.monotonic()>deadline:
                    raise TimeoutError('No prompt for '+command)
                buf+=read()
            reply,buf=buf.split(b'>',1)
            if b'OK' not in reply or b'?' in reply:
                raise ValueError('Adapter rejected '+command)
        write(b'ATMA\r')
    elif init:
        write(b'O\r')
    if sim and not elm:
        from simulator import slcan_writer
        sim.attach(channel, slcan_writer(write))
    try:
        while not stop.is_set():
            buf+=read()
            if b'\x07' in buf or (elm and (b'>' in buf or b'STOPPED' in buf)):
                raise ConnectionError('Monitor interrupted. Check AutoPID or adapter mode.')
            *lines,buf=buf.replace(b'\n',b'\r').split(b'\r')
            if len(buf)>4096:
                raise ValueError('Unexpected stream format')
            for raw in lines:
                line=raw.strip().decode('ascii','replace')
                item=gmlan(line) if elm else slcan(line)
                if item:
                    emit(*item)
    finally:
        if sim:
            sim.detach(channel)
        if elm or init:
            write(b' ' if elm else b'C\r')

def stream(config,stop,emit,sim=None,channel=None):
    kind,address,port=config
    if kind=='USB SLCAN':
        import serial
        with serial.Serial(address,int(port),timeout=.15,write_timeout=.1) as link:
            monitor(lambda:link.read(min(4096,link.in_waiting or 1)),link.write,stop,emit,sim=sim,channel=channel)
        return
    with socket.create_connection((address,int(port)),timeout=3) as link:
        link.settimeout(.2)
        def read():
            try:
                data=link.recv(16384)
            except socket.timeout:
                return b''
            if not data:
                raise ConnectionError('TCP disconnected')
            return data
        monitor(read,link.sendall,stop,emit,kind=='WiCAN GMLAN',kind=='WiCAN Pro',sim,channel)

def replay(path,speed,stop,pause,emit):
    names={}
    last=None
    with Path(path).open(errors='replace') as f:
        for line in f:
            if stop.is_set():
                return
            try:
                stamp,ch,msg=line.split()
                t=float(stamp.strip('()'))
                if not math.isfinite(t):
                    continue
                item=frame(*msg.split('#',1)) if '#' in msg else None
            except ValueError:
                continue
            if not item:
                continue
            if ch not in names:
                if len(names)>=2:
                    raise ValueError('Playback supports two channels')
                names[ch]=ch if ch in ('A','B') and ch not in names.values() else next(c for c in 'AB' if c not in names.values())
            if last is None:
                target=time.monotonic()
            else:
                target+=max(0,t-last)/speed
            last=t
            while pause.is_set() or target>time.monotonic():
                now=time.monotonic()
                paused=pause.is_set()
                if stop.wait(.04 if paused else max(0,min(.04,target-now))):
                    return
                if paused:
                    target+=time.monotonic()-now
            emit(names[ch],*item)
    if last is None:
        raise ValueError('No timestamped candump frames')
