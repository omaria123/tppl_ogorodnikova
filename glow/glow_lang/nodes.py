class Node:
    def __init__(self, line: int = 1, col: int = 1):
        self.line = line
        self.col = col


class Program(Node):
    def __init__(self, led_count: int, statements: list, line: int, col: int):
        super().__init__(line, col)
        self.led_count = led_count
        self.statements = statements


class SetColor(Node):
    def __init__(self, target, color: str, line: int, col: int):
        super().__init__(line, col)
        self.target = target  
        self.color = color


class SetBrightness(Node):
    def __init__(self, target, brightness: int, line: int, col: int):
        super().__init__(line, col)
        self.target = target  
        self.brightness = brightness


class TurnOn(Node):
    def __init__(self, target, line: int, col: int):
        super().__init__(line, col)
        self.target = target


class TurnOff(Node):
    def __init__(self, target, line: int, col: int):
        super().__init__(line, col)
        self.target = target


class Wait(Node):
    def __init__(self, duration: int, unit: str, line: int, col: int):
        super().__init__(line, col)
        self.duration = duration
        self.unit = unit  


class Repeat(Node):
    def __init__(self, count: int, body: list, line: int, col: int):
        super().__init__(line, col)
        self.count = count
        self.body = body