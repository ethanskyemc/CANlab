# CANlab 0.2 - initial receive-only SocketCAN and candump writer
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
        self.latest = {}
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
                        data = bytes([i, int(120+85*math.sin(t+i)+12*math.sin(5*t)), int(t*3)%256,0,0,0,0,int(t*20)%16])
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
            self.total += 1
            self.latest[key] = data
            self.hist[key].append(data)
