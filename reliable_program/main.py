import argparse
import csv
import queue
import socket
import struct
import sys
import threading
import time
import math

HOST = "84.237.21.36"
SECRET_KEY = b"isu_pt"
EXPECTED_HANDSHAKE = b"granted"
CONNECTIONS_PER_SERVER = 4

SERVERS = {
    "server1": {
        "host": HOST,
        "port": 5123,
        "packet_size": 15,
        "fmt": ">Qfh",
        "csv_file": "temp_pressure.csv",
        "headers": ["timestamp_us", "temperature", "pressure"],
    },
    "server2": {
        "host": HOST,
        "port": 5124,
        "packet_size": 21,
        "fmt": ">Qiii",
        "csv_file": "accel.csv",
        "headers": ["timestamp_us", "x", "y", "z"],
    },
}


def close_socket(sock):
    if sock is not None:
        try:
            sock.close()
        except OSError:
            pass


def recv_packet(sock: socket.socket, size: int, initial_timeout: float = 5.0) -> bytes:
    buf = bytearray()
    sock.settimeout(initial_timeout)
    while len(buf) < size:
        try:
            chunk = sock.recv(1024)
        except socket.timeout:
            break
        if not chunk:
            break
        buf.extend(chunk)
        if len(buf) < size:
            sock.settimeout(0.4)
    return bytes(buf)


def is_valid_packet(packet: bytes, expected_size: int) -> bool:
    return len(packet) == expected_size and sum(packet[:-1]) % 256 == packet[-1]


def is_valid_handshake(response: bytes) -> bool:
    if len(response) != len(EXPECTED_HANDSHAKE):
        return False
    return sum(a == b for a, b in zip(response, EXPECTED_HANDSHAKE)) >= 4


def is_sane_record(server_name: str, record: tuple) -> bool:
    if server_name == "server1":
        _, temp, press = record
        return math.isfinite(temp) and (-100.0 <= temp <= 200.0) and press > 0
    _, x, y, z = record
    return all(-1000 <= v <= 1000 for v in (x, y, z))


def connect_and_auth(host: str, port: int, timeout: float = 5.0) -> socket.socket:
    sock = socket.create_connection((host, port), timeout=timeout)
    try:
        sock.settimeout(timeout)
        sock.sendall(SECRET_KEY)
        response = recv_packet(sock, len(EXPECTED_HANDSHAKE), initial_timeout=timeout)
        if not is_valid_handshake(response):
            raise ConnectionError(f"Unexpected handshake response: {response!r}")
        return sock
    except Exception:
        close_socket(sock)
        raise


def collector_worker(server_name: str, cfg: dict, deadline: float, stop_event: threading.Event, 
    data_queue: queue.Queue, stats: dict, stats_lock: threading.Lock):

    received = 0
    valid = 0
    sock = None
    bad_streak = 0
    size = cfg["packet_size"]

    try:
        while not stop_event.is_set() and time.monotonic() < deadline:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                break

            timeout = min(5.0, max(0.3, remaining))

            if sock is None:
                try:
                    sock = connect_and_auth(cfg["host"], cfg["port"], timeout=timeout)
                    bad_streak = 0
                except OSError:
                    stop_event.wait(0.2)
                    continue

            try:
                sock.settimeout(timeout)
                sock.sendall(b"get")
                packet = recv_packet(sock, size, initial_timeout=timeout)
            except OSError:
                close_socket(sock)
                sock = None
                continue

            if not packet:
                close_socket(sock)
                sock = None
                continue

            if len(packet) % size == 0:
                got_valid = False
                for offset in range(0, len(packet), size):
                    sub = packet[offset : offset + size]
                    received += 1
                    if is_valid_packet(sub, size):
                        valid += 1
                        got_valid = True
                        record = struct.unpack(cfg["fmt"], sub[:-1])
                        if is_sane_record(server_name, record):
                            data_queue.put((server_name, record))
                if not got_valid:
                    close_socket(sock)
                    sock = None
            else:
                received += 1
                close_socket(sock)
                sock = None
    finally:
        close_socket(sock)
        with stats_lock:
            stats[server_name]["received"] += received
            stats[server_name]["valid"] += valid

def writer_worker(data_queue: queue.Queue, servers_cfg: dict, stats: dict):
    seen = {name: set() for name in servers_cfg}
    files = {}
    writers = {}

    try:
        for name, cfg in servers_cfg.items():
            f = open(cfg["csv_file"], "w", newline="", encoding="utf-8")
            files[name] = f
            w = csv.writer(f)
            w.writerow(cfg["headers"])
            f.flush()
            writers[name] = w

        while True:
            item = data_queue.get()
            if item is None:
                data_queue.task_done()
                break

            server_name, record = item
            if record not in seen[server_name]:
                seen[server_name].add(record)
                writers[server_name].writerow(record)
                files[server_name].flush()
                stats[server_name]["saved"] += 1

            data_queue.task_done()
    finally:
        for f in files.values():
            f.close()


def run_collection(duration: float, connections_per_server: int = CONNECTIONS_PER_SERVER, 
    servers_cfg: dict = None) -> dict:
    if servers_cfg is None:
        servers_cfg = SERVERS

    stats = {name: {"received": 0, "valid": 0, "saved": 0} for name in servers_cfg}
    stats_lock = threading.Lock()
    data_queue = queue.Queue()
    stop_event = threading.Event()

    writer = threading.Thread(target=writer_worker, args=(data_queue, servers_cfg, stats))
    writer.start()

    deadline = time.monotonic() + duration
    workers = []
    for name, cfg in servers_cfg.items():
        for _ in range(connections_per_server):
            t = threading.Thread(target=collector_worker, args=(name, cfg, deadline, stop_event, data_queue, stats, stats_lock))
            t.start()
            workers.append(t)

    try:
        for t in workers:
            while t.is_alive():
                t.join(timeout=0.2)
    except KeyboardInterrupt:
        stop_event.set()
        for t in workers:
            t.join()
    finally:
        data_queue.put(None)
        writer.join()

    return stats


def main(argv=None):
    parser = argparse.ArgumentParser(description="Reliable parallel telemetry collector")
    parser.add_argument(
        "--duration",
        type=float,
        default=60.0,
        help="Collection duration in seconds (default: 60)",
    )

    try:
        args = parser.parse_args(argv)
    except SystemExit as e:
        return e.code if isinstance(e.code, int) else 1

    if args.duration <= 0:
        print("Error: --duration must be positive", file=sys.stderr)
        return 1

    stats = run_collection(duration=args.duration)

    for name in ("server1", "server2"):
        s = stats[name]
        print(f"{name}: received={s['received']}, valid={s['valid']}, saved={s['saved']}")

    return 0


if __name__ == "__main__":
    sys.exit(main())