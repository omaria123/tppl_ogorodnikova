from enum import Enum, auto


class TokenType(Enum):
    LEDS = auto()
    SET = auto()
    COLOR = auto()
    BRIGHTNESS = auto()
    ALL = auto()
    ON = auto()
    OFF = auto()
    WAIT = auto()
    REPEAT = auto()
    MS = auto()
    S = auto()
    INTEGER = auto()
    COLOR_LITERAL = auto()
    SEMI = auto()
    PERCENT = auto()
    LBRACE = auto()
    RBRACE = auto()
    EOF = auto()


KEYWORDS = {
    "leds": TokenType.LEDS,
    "set": TokenType.SET,
    "color": TokenType.COLOR,
    "brightness": TokenType.BRIGHTNESS,
    "all": TokenType.ALL,
    "on": TokenType.ON,
    "off": TokenType.OFF,
    "wait": TokenType.WAIT,
    "repeat": TokenType.REPEAT,
    "ms": TokenType.MS,
    "s": TokenType.S,
}


class Token:
    def __init__(self, token_type: TokenType, value: str, line: int, col: int):
        self.type = token_type
        self.value = value
        self.line = line
        self.col = col

    def __repr__(self):
        return f"Token({self.type.name}, {self.value!r}, {self.line}:{self.col})"