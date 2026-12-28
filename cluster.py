# CANlab 0.5.4 | Replay-only USB telemetry for a dedicated Cayenne bench cluster
import threading
import time
import serial

class Cluster:
    def __init__(self,port,source,stop,pause):
        self.port=port
        self.source=source
        self.stop=stop
        self.pause=pause
        self.lock=threading.Lock()
        self.done=threading.Event()
        self.fields={}
        self.error=''
        self.count=0

    def observe(self,ch,key,data):
        if ch!=self.source:
            return
        value=None
        if key=='0C9' and len(data)==8:
            value=('rpm',min(8000,round(int.from_bytes(data[1:3],'big')/4)))
        elif key=='3E9' and len(data)==8:
            value=('speed',min(350,round(int.from_bytes(data[:2],'big')/64)))
        elif key=='140' and len(data)==3:
            value=('turns',(data[2]>>2)&3)
        elif key=='1F5' and len(data)==8:
            gear=(data[0]>>4)&15
            value=('gear',gear if 1<=gear<=8 else 0)
        if value:
            with self.lock:
                self.fields[value[0]]=(value[1],time.monotonic())

    def packet(self):
        with self.lock:
            now=time.monotonic()
            def read(k):
                val,stamp=self.fields.get(k,(0,0))
                return val if now-stamp<1 else 0
            return ('D %d %d %d %d\n'%tuple(read(k) for k in ('rpm','speed','gear','turns'))).encode()

    def pump(self):
        try:
            while not self.done.is_set() and not self.stop.is_set():
                if self.pause.is_set():
                    with self.lock:
                        self.fields.clear()
                self.link.write(self.packet())
                reply=self.link.readline().strip()
                if reply!=b'OK':
                    raise OSError(reply.decode(errors='replace') or 'Cluster USB timeout')
                self.count+=1
                self.done.wait(.04)
        except Exception as exc:
            self.error=str(exc)
            self.stop.set()

    def play(self,run):
        with serial.Serial(self.port,115200,timeout=.25,write_timeout=.3) as link:
            self.link=link
            last=""
            for _ in range(24):
                if self.stop.is_set():
                    return
                link.write(b'CANLAB?\n')
                reply=link.readline().strip()
                if reply==b'CAYENNE-TWAI/1':
                    break
                if reply:
                    last=reply.decode('ascii','replace')[:100]
                if reply.startswith(b'ERR TWAI init'):
                    raise OSError(last+' • Flash CayenneBench 0.5.4 or check TWAI pins')
            else:
                raise OSError(self.port+' • '+(last or 'No USB reply. Check CDC On Boot and firmware.'))
            link.reset_input_buffer()
            worker=threading.Thread(target=self.pump,daemon=True)
            worker.start()
            try:
                run()
            finally:
                self.done.set()
                worker.join()
                link.write(b'STOP\n')
                link.flush()
            if self.error:
                raise OSError(self.error)
            if not self.fields and not self.stop.is_set():
                raise ValueError('No Silverado signals on selected replay channel')
