import os
import signal
import socket
import sys
import time
import threading
from spherov2 import scanner
from spherov2.sphero_edu import SpheroEduAPI, EventType
from spherov2.commands.sensor import CollisionDetectionMethods
from spherov2.commands.sensor import Sensor
from functools import partial

import bleak

HOST = '127.0.0.1'
PORT = 5000

# spherov2 giver Bluetooth 5 sekunder til at forbinde. Det er for kort på Windows:
# forsøget opgives, mens Windows forbinder videre i baggrunden, og når det opgivne
# forsøg ryddes op, rives den nye forbindelse ned ("Not connected").
_BleakClient = bleak.BleakClient


class PatientBleakClient(_BleakClient):
    def __init__(self, *args, timeout=5.0, **kwargs):
        super().__init__(*args, timeout=max(timeout, 20.0), **kwargs)


bleak.BleakClient = PatientBleakClient


def ask_toy_name():
    # Navnet kan angives ved start: python sphero_bridge_sensors.py SB-1234
    if len(sys.argv) > 1:
        return sys.argv[1].strip()
    name = ''
    while not name:
        name = input('Skriv robottens navn (fx SB-1234): ').strip().upper()
    return name


def values(d):
    if not isinstance(d, dict):
        return None
    return d

original_collision_decoder = Sensor.collision_detected_notify[1]


def inspect_collision_packet(listener, packet):
    if len(packet.data) == 16:
        listener(None)
    elif len(packet.data) == 18:
        original_collision_decoder(listener, packet)
    else:
        print(
            'Ukendt kollisionspakke:',
            len(packet.data),
            'bytes',
            flush=True
        )


Sensor.collision_detected_notify = (
    Sensor.collision_detected_notify[0],
    inspect_collision_packet
)


def open_server():
    # Porten tages, før robotten forbindes. Så kan en ekstra bro ikke
    # stjæle robotten fra en bro, der allerede kører.
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    if sys.platform == 'win32':
        server.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
    else:
        server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    try:
        server.bind((HOST, PORT))
    except OSError:
        server.close()
        raise RuntimeError('Port ' + str(PORT) + ' er optaget. Kører broen allerede i et andet vindue? '
                           'Luk den, og prøv igen.')
    server.listen(1)
    return server


def connect_robot(toy_name, attempts=6):
    # Søger og forbinder flere gange, så der er tid til at vække robotten.
    for attempt in range(1, attempts + 1):
        print('Searching for', toy_name, '...', flush=True)
        try:
            toy = scanner.find_toy(toy_name=toy_name, timeout=5)
        except scanner.ToyNotFoundError:
            print('Fandt ikke robotten (forsøg', attempt, 'af', str(attempts) + ').',
                  'Væk den ved at sætte den på opladeren og tage den af igen.', flush=True)
            continue
        toy.add_collision_detected_notify_listener = partial(
            toy._add_listener,
            Sensor.collision_detected_notify
        )
        sphero = SpheroEduAPI(toy)
        try:
            sphero.__enter__()
        except Exception as exc:
            print('Kunne ikke forbinde (forsøg', attempt, 'af', str(attempts) + '):',
                  describe(exc), flush=True)
            # Giv Windows tid til at rydde en gammel forbindelse op
            time.sleep(5)
            continue
        print('Connected to', toy_name, flush=True)
        return toy, sphero
    raise RuntimeError('Sphero not found: ' + toy_name +
                       '. Tjek navnet, at Bluetooth er tændt, og at robotten er vågen og ikke '
                       'forbundet til et andet program.')


def describe(exc):
    return str(exc) or type(exc).__name__


# Sender en besked til Processing, hvis Processing er forbundet
current_send = None
# Sættes, når vagten har opdaget, at robotten er væk. Så håndterer vagten afslutningen.
robot_lost = threading.Event()


def finish(code):
    # Som .exe lukker vinduet ellers, før eleven kan læse beskeden
    if getattr(sys, 'frozen', False):
        input('Tryk Enter for at lukke ...')
    os._exit(code)


def install_shutdown(sphero):
    # Afbryder forbindelsen til robotten pænt, også når vinduet lukkes med krydset.
    # Ellers hænger Windows' Bluetooth-forbindelse, og næste start fejler.
    done = threading.Event()

    def shutdown():
        if done.is_set():
            return
        done.set()
        worker = threading.Thread(target=sphero.__exit__, args=(None, None, None), daemon=True)
        worker.start()
        worker.join(4)

    if sys.platform == 'win32':
        import ctypes
        handler_type = ctypes.WINFUNCTYPE(ctypes.c_int, ctypes.c_uint)

        def on_console_event(event):
            # 0 = Ctrl+C, 1 = Ctrl+Break, 2 = vinduet lukkes
            if event in (0, 1, 2):
                print('Lukker forbindelsen til robotten ...', flush=True)
                shutdown()
                os._exit(0)
            return 0

        install_shutdown.handler = handler_type(on_console_event)
        ctypes.windll.kernel32.SetConsoleCtrlHandler(install_shutdown.handler, True)
    elif hasattr(signal, 'SIGHUP'):
        # Mac: Terminal-vinduet lukkes
        def on_hangup(signum, frame):
            raise KeyboardInterrupt
        signal.signal(signal.SIGHUP, on_hangup)
    return shutdown


def watch_connection(toy, shutdown):
    # Opdager, hvis robotten mister forbindelsen, i stedet for at broen hænger.
    def loop():
        while True:
            time.sleep(1)
            try:
                connected = toy._Toy__adapter._BleakAdapter__device.is_connected
            except AttributeError:
                return  # Anden version af spherov2: vagten springes over
            if not connected:
                robot_lost.set()
                print('Forbindelsen til robotten blev afbrudt. '
                      'Luk broen, væk robotten, og start broen igen.', flush=True)
                if current_send:
                    current_send('ERROR,Robot disconnected')
                # Frigiv forbindelsen i Windows, så næste start kan forbinde
                shutdown()
                finish(1)

    threading.Thread(target=loop, daemon=True).start()


def main():
    toy_name = ask_toy_name()
    with open_server() as server:
        toy, sphero = connect_robot(toy_name)
        shutdown = install_shutdown(sphero)
        watch_connection(toy, shutdown)
        try:
            serve(server, toy, sphero)
        finally:
            shutdown()


def serve(server, toy, sphero):
    toy.configure_collision_detection(
        CollisionDetectionMethods.ACCELEROMETER_BASED_DETECTION,
        x_threshold=30,
        y_threshold=40,
        x_speed=90,
        y_speed=130,
        dead_time=1
    )
    print('Waiting for Processing on', HOST, PORT, flush=True)
    while True:
        conn, addr = server.accept()
        with conn:
            print('Processing connected:', addr, flush=True)
            send_lock = threading.Lock()
            running = threading.Event()
            running.set()

            def send(message):
                try:
                    with send_lock:
                        conn.sendall((message + '\n').encode('utf-8'))
                except OSError:
                    running.clear()

            global current_send
            current_send = send
            last_collision = 0.0

            def collision(api):
                nonlocal last_collision
                now = time.monotonic()

                with send_lock:
                    if now - last_collision < 0.5:
                        return
                    last_collision = now

                print('COLLISION modtaget fra robot', flush=True)
                send('COLLISION')

            def freefall(api):
                send('FREEFALL')

            # Event registration remains active during the connection.
            sphero.register_event(EventType.on_collision, collision)
            sphero.register_event(EventType.on_freefall, freefall)

            def stream():
                while running.is_set():
                    try:
                        a = values(sphero.get_acceleration())
                        o = values(sphero.get_orientation())
                        p = values(sphero.get_location())
                        if a and o and p:
                            send('SENSOR,{:.3f},{:.3f},{:.3f},{:.1f},{:.1f},{:.1f},{:.1f},{:.1f}'.format(
                                a['x'], a['y'], a['z'], o['pitch'], o['roll'], o['yaw'], p['x'], p['y']))
                    except (KeyError, TypeError, ValueError) as exc:
                        print('Sensor values unavailable:', exc, flush=True)
                    time.sleep(0.1)

            worker = threading.Thread(target=stream, daemon=True)
            worker.start()
            try:
                with conn.makefile('r', encoding='utf-8') as incoming:
                    for line in incoming:
                        command = line.strip().split(',')
                        try:
                            if command[0] == 'STOP':
                                sphero.stop_roll()
                            elif command[0] == 'TEST_COLLISION':
                                print('TEST: Sender kunstig COLLISION til Processing', flush=True)
                                send('COLLISION')
                            elif command[0] == 'ROLL' and len(command) == 4:
                                heading = int(command[1])
                                speed = int(command[2])
                                duration = float(command[3])
                                if not (0 <= heading <= 359 and 0 <= speed <= 255 and 0 < duration <= 10):
                                    raise ValueError('ROLL values out of range')
                                sphero.roll(heading, speed, duration)
                            else:
                                send('ERROR,Unknown command')
                        except (ValueError, TypeError) as exc:
                            send('ERROR,' + str(exc))
            finally:
                current_send = None
                running.clear()
                sphero.stop_roll()
                worker.join(timeout=1)
                print('Processing disconnected', flush=True)


if __name__ == '__main__':
    try:
        main()
    except KeyboardInterrupt:
        pass
    except Exception as exc:
        if robot_lost.is_set():
            # Vagten har allerede forklaret problemet og lukker broen
            threading.Event().wait()
        print('Fejl:', describe(exc), flush=True)
        # Som .exe lukker vinduet ellers, før eleven kan læse fejlen
        if getattr(sys, 'frozen', False):
            input('Tryk Enter for at lukke ...')
        else:
            raise
