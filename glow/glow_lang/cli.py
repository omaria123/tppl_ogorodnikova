import argparse
import sys

from .errors import GlowError
from .interpreter import Interpreter
from .backend import SimulationBackend, DeviceBackend, PosixSerialTransport


def main(argv=None):
    parser = argparse.ArgumentParser(description="Glow DSL interpreter")
    parser.add_argument("source_file", help="Path to .glow program file")
    parser.add_argument(
        "--port",
        help="Serial port for real/emulated device mode (e.g. /dev/pts/13)",
        default=None,
    )

    try:
        args = parser.parse_args(argv)
    except SystemExit as e:
        return e.code if isinstance(e.code, int) else 1

    try:
        with open(args.source_file, "r", encoding="utf-8") as f:
            source = f.read()
    except OSError as e:
        print(f"Error reading file '{args.source_file}': {e}", file=sys.stderr)
        return 1

    if args.port:
        backend = DeviceBackend(PosixSerialTransport(args.port)) #, verbose=True 
    else:
        backend = SimulationBackend()

    interpreter = Interpreter(args.source_file, backend=backend)
    try:
        interpreter.interpret(source)
    except GlowError as err:
        print(err, file=sys.stderr)
        return 1

    if isinstance(backend, SimulationBackend):
        print(backend.format_output())

    return 0