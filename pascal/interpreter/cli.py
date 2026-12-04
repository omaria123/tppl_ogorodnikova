import json
import sys
from .interpreter import Interpreter
from .errors import InterpreterError


def main(argv=None):
    if argv is None:
        argv = sys.argv[1:]

    if len(argv) < 1:
        print("Usage: python main.py <source_file>", file=sys.stderr)
        return 1

    filename = argv[0]
    try:
        with open(filename, "r", encoding="utf-8") as f:
            source = f.read()
    except OSError as e:
        print(f"Error reading file '{filename}': {e}", file=sys.stderr)
        return 1

    interpreter = Interpreter(filename)
    try:
        result = interpreter.interpret(source)
    except InterpreterError as err:
        print(err, file=sys.stderr)
        return 1

    print(json.dumps(result, sort_keys=True))
    return 0