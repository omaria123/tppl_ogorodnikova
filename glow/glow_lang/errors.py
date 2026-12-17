class GlowError(Exception):
    pass


class LexicalError(GlowError):
    def __init__(self, filename: str, line: int, col: int, message: str):
        super().__init__(f"{filename}:{line}:{col}: lexical: {message}")
        self.filename = filename
        self.line = line
        self.col = col
        self.message = message


class SyntaxError_(GlowError):
    def __init__(self, filename: str, line: int, col: int, message: str):
        super().__init__(f"{filename}:{line}:{col}: syntax: {message}")
        self.filename = filename
        self.line = line
        self.col = col
        self.message = message


class SemanticError(GlowError):
    def __init__(self, errors: list):
        super().__init__("\n".join(errors))
        self.errors = errors


class DeviceError(GlowError):
    pass