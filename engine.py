# CANlab 0.5.1 - global search, bit transition tracker, initial receive-only SocketCAN and candump writer
from hunt import Hunt
from simulator import Simulator
from links import stream,replay
import math, time, socket, struct, pathlib, threading, collections, copy

def interfaces():
    names = []
    for p in pathlib.Path('/sys/class/net').glob('*/type'):
        try:
            if p.read_text().strip() == '280':
                names.append(p.parent.name)
        except OSError:
            pass
    return ['Demo'] + sorted(names)

def parse(raw):
    ident, n, flags = struct.unpack_from('=IBB', raw)
    extended = bool(ident & 0x80000000)
    key = format(ident & (0x1fffffff if extended else 2047), '08X' if extended else '03X')
    data = raw[8:8+n]
    if ident & 0x40000000:
        return key, b'', '#R'+str(n)
    return key, data, ('##%X'%flags if len(raw)==72 else '#') + data.hex().upper()

class Engine:
    def __init__(self):
        self.lock = threading.Lock()
        self.file = None
        self.error = ''
        self.thread = None
        self.sim = Simulator(self)
        self.reset()

    def reset(self):
        self.name='Disconnected'
        self.recent=collections.deque(maxlen=5)
        self.workers=[]
        self.pause=threading.Event()
        self.states={}
        self.config=[]
        self.changed={}
        self.latest = {}
        self.hunt = Hunt()
        self.switch = False
        self.count = collections.Counter()
        self.rate = {}
        self.activity = {}
        self.base = {}
        self.total = 0
        self.hist = collections.defaultdict(lambda:collections.deque(maxlen=180))
        self.stop = threading.Event()

    def close(self, keep_bench=False):
        self.sim.stop()
        self.stop.set()
        for worker in self.workers:
            worker.join()
        if keep_bench:
            self.sim.reset_connection()
        else:
            self.sim.close()
        with self.lock:
            if self.file:
                self.file.close()
                self.file = None

    def start(self,name):
        self.configure([('Demo' if name=='Demo' else 'SocketCAN',name,'')])

    def configure(self,configs,target=None):
        self.close(keep_bench=True)
        self.reset()
        self.config=configs
        self.target=target
        self.name='Demo' if configs[0][0]=='Demo' else 'Replay' if configs[0][0]=='Replay' else 'Capture'
        self.error=''
        for ch,cfg in zip('AB',configs):
            self.states[ch]='Opening'
            worker=threading.Thread(target=self.receive,args=(ch,cfg),daemon=True)
            self.workers.append(worker)
            worker.start()

    def receive(self,ch,cfg):
        def emit(channel,key,data,payload):
            self.states[channel]='Connected'
            self.sim.receive(channel,key,data,payload)
            self.add(channel+':'+key,data,payload)
        try:
            if cfg[0]=='Replay':
                if self.target:
                    from cluster import Cluster
                    device=Cluster(*self.target,self.stop,self.pause)
                    self.states[ch]='Checking CayenneBench USB'
                    def forward(channel,key,data,payload):
                        emit(channel,key,data,payload)
                        device.observe(channel,key,data)
                        self.states[ch]='Cayenne • '+str(device.count)+' USB updates'
                    device.play(lambda:replay(cfg[1],float(cfg[2]),self.stop,self.pause,forward))
                else:
                    replay(cfg[1],float(cfg[2]),self.stop,self.pause,emit)
                self.states[ch]='Stopped' if self.stop.is_set() else 'Finished'
                return
            if cfg[0]=='Kvaser Mac':
                from mac_adapter import receive
                receive(cfg,self.stop,lambda *args:emit(ch,*args),
                        lambda:self.states.update({ch:'Listening'}),self.sim,ch)
                return
            if cfg[0] in ('SocketCAN','Demo'):
                self.loop(cfg[1],lambda *args:emit(ch,*args),ch)
            else:
                stream(cfg,self.stop,lambda *args:emit(ch,*args),self.sim,ch)
        except Exception as exc:
            self.states[ch]='Error: '+str(exc)
            self.error=ch+' • '+str(exc)

        finally:
            self.sim.detach(ch)

    def loop(self,name,emit,ch):
        try:
            if name == 'Demo':
                while not self.stop.wait(.05):
                    t = time.monotonic()
                    for i in range(10):
                        data = bytes([i, int(120+85*math.sin(t+i)+12*math.sin(5*t)), int(t*3)%256,0,8 if i==3 and self.switch else 0,0,0,int(t*20)%16])
                        emit('%03X'%(0x120+i),data,'#'+data.hex().upper())
                return
            with socket.socket(socket.AF_CAN,socket.SOCK_RAW,socket.CAN_RAW) as s:
                s.setsockopt(socket.SOL_CAN_RAW,socket.CAN_RAW_FD_FRAMES,1)
                s.settimeout(.2)
                if hasattr(socket, 'CAN_RAW_ERR_FILTER'):
                    s.setsockopt(socket.SOL_CAN_RAW, socket.CAN_RAW_ERR_FILTER,
                                 struct.pack('=I', 0x40))
                s.bind((name,))
                def transmit(frame):
                    ident = frame.id | (0x80000000 if frame.extended else 0)
                    raw = struct.pack('=IB3x8s', ident, frame.length, bytes(frame.data))
                    if s.send(raw, socket.MSG_DONTWAIT) != len(raw):
                        raise IOError('Incomplete SocketCAN write')
                self.sim.attach(ch, transmit)
                self.states[ch] = 'Listening'
                while not self.stop.is_set():
                    try:
                        raw = s.recv(72)
                        if struct.unpack_from('=I', raw)[0] & 0x20000000:
                            raise IOError('SocketCAN bus off')
                        emit(*parse(raw))
                    except socket.timeout:
                        continue
        except Exception as e:
            raise

    def add(self,key,data,payload):
        with self.lock:
            if self.file:
                channel,_,ident=key.rpartition(':')
                self.file.write(f'({time.time():.6f}) {channel or self.name} {ident}{payload}\n')
            self.hunt.observe(key,data)
            self.recent.appendleft((time.time(),key,data))
            self.total += 1
            now = time.monotonic()
            self.count[key] += 1
            self.rate.setdefault(key, collections.deque(maxlen=20000)).append(now)
            old = self.latest.get(key, b'')
            if old and old!=data:
                self.changed[key]=now
            if old != data:
                for i,(a,b) in enumerate(zip(old,data)):
                    mask = a ^ b
                    while mask:
                        bit = mask.bit_length()-1
                        mask ^= 1 << bit
                        pair = (key,8*i+bit)
                        n,last,burst = self.activity.get(pair,(0,-10,0))
                        self.activity[pair] = (n+1,now,burst+1 if now-last<.25 else 1)
            self.latest[key] = data
            self.hist[key].append(data)

    def snapshot(self):
        """Copy only monitor data, without sockets, recordings or simulator resources."""
        with self.lock:
            frozen = copy.copy(self)
            frozen.timestamp = time.monotonic()
            frozen.latest = self.latest.copy()
            frozen.base = self.base.copy()
            frozen.changed = self.changed.copy()
            frozen.activity = self.activity.copy()
            frozen.count = self.count.copy()
            frozen.hist = {key: tuple(history) for key, history in self.hist.items()}
            frozen.rate = {key: deque.copy() for key, deque in self.rate.items()}
            frozen.recent = self.recent.copy()
            frozen.hunt = copy.deepcopy(self.hunt)
            frozen.states = self.states.copy()
            return frozen

    def inspect(self,key,col):
        now = getattr(self, 'timestamp', time.monotonic())
        data = self.latest.get(key,b'')
        base = self.base.get(key,b'')
        stats = {}
        for name,q in self.rate.items():
            while q and q[0] <= now-1:
                q.popleft()
            stats[name] = [len(q),self.count[name]]
        cells = []
        for i,v in enumerate(data):
            for bit in reversed(range(8)):
                n,last,burst = self.activity.get((key,8*i+bit),(0,-10,0))
                value = (v>>bit)&1
                age = now-last
                mode = 0 if age>=1 else 3 if burst>=4 and age<.35 else 1 if value else 2
                diff = i<len(base) and bool((base[i]^v)&(1<<bit))
                cells.append([value,n,mode,diff,max(0,1-age)])
        return dict(**self.hunt.summary(),stats=stats,cells=cells,baseline=key in self.base)
