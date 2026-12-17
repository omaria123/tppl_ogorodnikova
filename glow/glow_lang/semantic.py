from .errors import SemanticError
from .nodes import Program, SetColor, SetBrightness, TurnOn, TurnOff, Wait, Repeat

MAX_WAIT_MS = 60_000  

class SemanticAnalyzer:
    def __init__(self, max_wait_ms: int = MAX_WAIT_MS):
        self.max_wait_ms = max_wait_ms

    def analyze(self, program: Program) -> None:
        errors = []
        led_count = program.led_count

        if led_count <= 0:
            errors.append(
                f"Строка {program.line}: количество светодиодов должно быть положительным (получено {led_count})"
            )

        self._check_statements(program.statements, led_count, errors)

        if errors:
            raise SemanticError(errors)

    def _check_target(self, target, led_count: int, line: int, errors: list):
        if target == "all":
            return
        if led_count > 0 and not (0 <= target < led_count):
            errors.append(
                f"Строка {line}: индекс светодиода {target} вне диапазона 0..{led_count - 1}"
            )

    def _check_statements(self, statements: list, led_count: int, errors: list):
        for stmt in statements:
            if isinstance(stmt, (SetColor, TurnOn, TurnOff)):
                self._check_target(stmt.target, led_count, stmt.line, errors)
            elif isinstance(stmt, SetBrightness):
                self._check_target(stmt.target, led_count, stmt.line, errors)
                if not (0 <= stmt.brightness <= 100):
                    errors.append(
                        f"Строка {stmt.line}: яркость {stmt.brightness}% вне диапазона 0-100%"
                    )
            elif isinstance(stmt, Wait):
                duration_ms = stmt.duration * 1000 if stmt.unit == "s" else stmt.duration
                if duration_ms > self.max_wait_ms:
                    errors.append(
                        f"Строка {stmt.line}: длительность ожидания {stmt.duration}{stmt.unit} превышает предел {self.max_wait_ms}ms"
                    )
            elif isinstance(stmt, Repeat):
                self._check_statements(stmt.body, led_count, errors)