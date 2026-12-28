# CANlab 0.5.1 | Receive-only bridge to CANExplorer's MacCAN Leaf v3 backend
def receive(config, stop, emit, ready):
    from kvaser_mac import KvaserMacBus
    with KvaserMacBus(channel=int(config[1]),bitrate=int(config[2]),listen_only=True) as bus:
        ready()
        while not stop.is_set():
            msg=bus.recv(.1)
            if msg is None or msg.is_error_frame:
                continue
            key=format(msg.arbitration_id,'08X' if msg.is_extended_id else '03X')
            data=bytes(msg.data)
            payload='#R'+str(msg.dlc) if msg.is_remote_frame else '#'+data.hex().upper()
            emit(key,data,payload)
