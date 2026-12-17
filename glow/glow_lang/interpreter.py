from .lexer import Lexer
from .parser import Parser
from .semantic import SemanticAnalyzer
from .backend import ExecutionBackend, LedState, SimulationBackend
from .nodes import Node, Program, SetColor, SetBrightness, TurnOn, TurnOff, Wait, Repeat


class Interpreter:
    def __init__(self, filename: str = "<stdin>", backend: ExecutionBackend = None):
        self.filename = filename
        self.backend = backend if backend is not None else SimulationBackend()
        self.leds = []

    def _resolve_targets(self, target) -> list:
        if target == "all":
            return list(range(len(self.leds)))
        return [target]

    def visit(self, node: Node):
        method_name = f"visit_{type(node).__name__}"
        visitor = getattr(self, method_name)
        return visitor(node)

    def visit_Program(self, node: Program):
        self.leds = [LedState() for _ in range(node.led_count)]
        try:
            self.backend.on_init(self.leds)
            for stmt in node.statements:
                self.visit(stmt)
        finally:
            self.backend.finish()

    def visit_SetColor(self, node: SetColor):
        indices = self._resolve_targets(node.target)
        for idx in indices:
            self.leds[idx].color = node.color
        self.backend.on_state_change(self.leds, indices)

    def visit_SetBrightness(self, node: SetBrightness):
        indices = self._resolve_targets(node.target)
        for idx in indices:
            self.leds[idx].brightness = node.brightness
        self.backend.on_state_change(self.leds, indices)

    def visit_TurnOn(self, node: TurnOn):
        indices = self._resolve_targets(node.target)
        for idx in indices:
            self.leds[idx].is_on = True
        self.backend.on_state_change(self.leds, indices)

    def visit_TurnOff(self, node: TurnOff):
        indices = self._resolve_targets(node.target)
        for idx in indices:
            self.leds[idx].is_on = False
        self.backend.on_state_change(self.leds, indices)

    def visit_Wait(self, node: Wait):
        duration_ms = node.duration * 1000 if node.unit == "s" else node.duration
        self.backend.on_wait(duration_ms)

    def visit_Repeat(self, node: Repeat):
        for _ in range(node.count):
            for stmt in node.body:
                self.visit(stmt)

    def interpret(self, source: str):
        lexer = Lexer(source, self.filename)
        parser = Parser(lexer)
        tree = parser.parse()
        SemanticAnalyzer().analyze(tree)
        self.visit(tree)
        return self.backend