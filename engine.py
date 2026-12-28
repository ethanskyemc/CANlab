# CANlab 0.4.2 - global search, bit transition tracker, initial receive-only SocketCAN and candump writer
from hunt import Hunt
import math, time, socket, struct, pathlib, threading, collections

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
        self.reset()

    def reset(self):
        self.recent=collections.deque(maxlen=5)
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

    def close(self):
        self.stop.set()
        if self.thread:
            self.thread.join()
        with self.lock:
            if self.file:
                self.file.close()
                self.file = None

    def start(self, name):
        self.close()
        self.reset()
        self.error = ''
        self.name = name
        self.thread = threading.Thread(target=self.loop, daemon=True)
        self.thread.start()

    def loop(self):
        try:
            if self.name == 'Demo':
                while not self.stop.wait(.05):
                    t = time.monotonic()
                    for i in range(10):
                        data = bytes([i, int(120+85*math.sin(t+i)+12*math.sin(5*t)), int(t*3)%256,0,8 if i==3 and self.switch else 0,0,0,int(t*20)%16])
                        self.add('%03X'%(0x120+i),data,'#'+data.hex().upper())
                return
            with socket.socket(socket.AF_CAN,socket.SOCK_RAW,socket.CAN_RAW) as s:
                s.setsockopt(socket.SOL_CAN_RAW,socket.CAN_RAW_FD_FRAMES,1)
                s.settimeout(.2)
                s.bind((self.name,))
                while not self.stop.is_set():
                    try:
                        self.add(*parse(s.recv(72)))
                    except socket.timeout:
                        continue
        except Exception as e:
            self.error = str(e)

    def add(self,key,data,payload):
        with self.lock:
            if self.file:
                self.file.write(f'({time.time():.6f}) {self.name} {key}{payload}\n')
            self.hunt.observe(key,data)
            self.recent.appendleft((time.time(),key,data))
            self.total += 1
            now = time.monotonic()
            self.count[key] += 1
            self.rate.setdefault(key, collections.deque(maxlen=20000)).append(now)
            old = self.latest.get(key, b'')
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

    def inspect(self,key,col):
        now = time.monotonic()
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
