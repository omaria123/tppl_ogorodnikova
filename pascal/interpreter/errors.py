class InterpreterError(Exception):
    def __init__(self, filename: str, line: int, col: int, category: str, message: str):
        super().__init__(f"{filename}:{line}:{col}: {category}: {message}")
        self.filename = filename
        self.line = line
        self.col = col
        self.category = category
        self.message = message


class LexicalError(InterpreterError):
    def __init__(self, filename: str, line: int, col: int, message: str):
        super().__init__(filename, line, col, "lexical", message)


class SyntaxError_(InterpreterError):
    def __init__(self, filename: str, line: int, col: int, message: str):
        super().__init__(filename, line, col, "syntax", message)


class RuntimeError_(InterpreterError):
    def __init__(self, filename: str, line: int, col: int, message: str):
        super().__init__(filename, line, col, "runtime", message)