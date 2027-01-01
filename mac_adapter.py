# CANlab | Kvaser channel ownership and explicit simulator mode switching
def receive(config, stop, emit, ready, sim=None, channel=None):
    import can
    from kvaser_mac import KvaserMacBus

    while not stop.is_set():
        active = bool(sim and sim.active(channel))
        with KvaserMacBus(channel=int(config[1]), bitrate=int(config[2]),
                          listen_only=not active) as bus:
            def transmit(frame):
                bus.send(can.Message(arbitration_id=frame.id, is_extended_id=frame.extended,
                                     data=bytes(frame.data[:frame.length])), timeout=0)
            if sim:
                sim.attach(channel, transmit if active else None)
            ready()
            try:
                while not stop.is_set() and (not sim or active == sim.active(channel)):
                    msg = bus.recv(.02)
                    if msg is None:
                        continue
                    if msg.is_error_frame:
                        if active:
                            raise IOError('Kvaser reported a CAN error')
                        continue
                    key = format(msg.arbitration_id, '08X' if msg.is_extended_id else '03X')
                    data = bytes(msg.data)
                    payload = '#R' + str(msg.dlc) if msg.is_remote_frame else '#' + data.hex().upper()
                    emit(key, data, payload)
            finally:
                if sim:
                    sim.attach(channel, None)
