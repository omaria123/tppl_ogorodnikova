import csv
import socket
import struct
import threading
import pytest

from main import is_valid_packet, run_collection, main


def make_packet(fmt: str, *values, corrupt_checksum: bool = False) -> bytes:
    payload = struct.pack(fmt, *values)
    chksum = sum(payload) % 256
    if corrupt_checksum:
        chksum = (chksum + 1) % 256
    return payload + bytes([chksum])


class MockTelemetryServer:

    def __init__(self, fmt: str, packets: list):
        self.fmt = fmt
        self.packets = packets
        self.idx = 0
        self.lock = threading.Lock()
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.sock.bind(("127.0.0.1", 0))
        self.sock.listen(8)
        self.port = self.sock.getsockname()[1]
        self.running = True
        threading.Thread(target=self._serve, daemon=True).start()

    def _serve(self):
        self.sock.settimeout(0.2)
        while self.running:
            try:
                conn, _ = self.sock.accept()
            except socket.timeout:
                continue
            except OSError:
                break
            threading.Thread(target=self._handle_client, args=(conn,), daemon=True).start()

    def _handle_client(self, conn: socket.socket):
        with conn:
            conn.settimeout(0.5)
            try:
                if conn.recv(6) != b"isu_pt":
                    return
                conn.sendall(b"granted")
                while self.running:
                    if conn.recv(3) != b"get":
                        break
                    with self.lock:
                        pkt = self.packets[self.idx % len(self.packets)]
                        self.idx += 1
                    if pkt == b"DROP":
                        break
                    conn.sendall(pkt)
            except OSError:
                pass

    def stop(self):
        self.running = False
        self.sock.close()


def test_is_valid_packet():
    good = make_packet(">Qfh", 1000, 21.5, 1013)
    bad_chk = make_packet(">Qfh", 1000, 21.5, 1013, corrupt_checksum=True)
    assert is_valid_packet(good, 15) is True
    assert is_valid_packet(bad_chk, 15) is False
    assert is_valid_packet(good[:-2], 15) is False


def test_parallel_collection_dedup_and_reliability(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)

    s1_packets = [
        make_packet(">Qfh", 1000001, 22.5, 1010),
        make_packet(">Qfh", 1000001, 22.5, 1010),
        make_packet(">Qfh", 1000002, 23.0, 1012, corrupt_checksum=True),
        b"\x00\x01\x02",
        b"DROP",
        make_packet(">Qfh", 1000003, 24.0, 1015),
    ]
    s2_packets = [
        make_packet(">Qiii", 2000001, 10, -20, 980),
        make_packet(">Qiii", 2000001, 10, -20, 980),
        make_packet(">Qiii", 2000002, 11, -21, 981, corrupt_checksum=True),
    ]

    srv1 = MockTelemetryServer(">Qfh", s1_packets)
    srv2 = MockTelemetryServer(">Qiii", s2_packets)

    try:
        cfg = {
            "server1": {
                "host": "127.0.0.1",
                "port": srv1.port,
                "packet_size": 15,
                "fmt": ">Qfh",
                "csv_file": "temp_pressure.csv",
                "headers": ["timestamp_us", "temperature", "pressure"],
            },
            "server2": {
                "host": "127.0.0.1",
                "port": srv2.port,
                "packet_size": 21,
                "fmt": ">Qiii",
                "csv_file": "accel.csv",
                "headers": ["timestamp_us", "x", "y", "z"],
            },
        }

        stats = run_collection(duration=0.6, connections_per_server=2, servers_cfg=cfg)

        assert stats["server1"]["received"] > stats["server1"]["valid"]
        assert stats["server1"]["valid"] >= stats["server1"]["saved"]
        assert stats["server1"]["saved"] == 2

        assert stats["server2"]["received"] > stats["server2"]["valid"]
        assert stats["server2"]["saved"] == 1

        with open(tmp_path / "temp_pressure.csv", encoding="utf-8") as f:
            rows1 = list(csv.reader(f))
        assert rows1[0] == ["timestamp_us", "temperature", "pressure"]
        assert {r[0] for r in rows1[1:]} == {"1000001", "1000003"}

        with open(tmp_path / "accel.csv", encoding="utf-8") as f:
            rows2 = list(csv.reader(f))
        assert rows2[0] == ["timestamp_us", "x", "y", "z"]
        assert rows2[1] == ["2000001", "10", "-20", "980"]
    finally:
        srv1.stop()
        srv2.stop()


def test_cli_validation(capsys):
    assert main(["--duration", "0"]) == 1
    assert "positive" in capsys.readouterr().err

    assert main(["--duration", "-5"]) == 1
    assert "positive" in capsys.readouterr().err

    assert main(["--unknown"]) == 2