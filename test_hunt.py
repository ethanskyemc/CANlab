# CANlab 0.5.0 | Global search regression tests
from hunt import Hunt
h=Hunt('learn')
for n in (0,1,0):
    h.observe('110',bytes([n]))
    h.observe('00000110',bytes(64))
h.observe('123',b'a')
h.watch()
h.observe('110',b'\x81')
h.observe('110',b'\x00')
h.observe('123',b'b')
h.observe('00000110',bytes(63)+b'\x80')
assert h.summary()['hits']=={'110:7':['110',0,7,0,2],'00000110:511':['00000110',63,7,0,1]}
h.observe('110',b'')
assert '110:7' not in h.summary()['hits']
