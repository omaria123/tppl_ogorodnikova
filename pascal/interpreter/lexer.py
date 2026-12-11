from .token import Token, TokenType
from .errors import LexicalError


class Lexer:
    def __init__(self, source: str, filename: str = "<stdin>"):
        self.source = source
        self.filename = filename
        self.pos = 0
        self.length = len(source)
        self.line = 1
        self.col = 1

    def _peek(self, offset: int = 0):
        idx = self.pos + offset
        if idx < self.length:
            return self.source[idx]
        return None

    def _advance(self):
        char = self.source[self.pos]
        self.pos += 1
        if char == "\n":
            self.line += 1
            self.col = 1
        else:
            self.col += 1
        return char

    def _skip_whitespace(self):
        while self.pos < self.length and self._peek() in (" ", "\t", "\r", "\n"):
            self._advance()

    def _read_identifier_or_keyword(self, line: int, col: int) -> Token:
        start = self.pos
        while self.pos < self.length:
            c = self._peek()
            if c is not None and (c.isalnum() or c == "_"):
                self._advance()
            else:
                break
        val = self.source[start:self.pos]
        upper_val = val.upper()
        if upper_val == "BEGIN":
            return Token(TokenType.BEGIN, val, line, col)
        if upper_val == "END":
            return Token(TokenType.END, val, line, col)
        if upper_val == "PRINT":
            return Token(TokenType.PRINT, val, line, col)
        if upper_val == "MOD":
            return Token(TokenType.MOD, val, line, col)
        return Token(TokenType.ID, val, line, col)

    def _read_number(self, line: int, col: int) -> Token:
        start = self.pos
        while self.pos < self.length and self._peek().isdigit():
            self._advance()

        if self._peek() == "." and self._peek(1) is not None and self._peek(1).isdigit():
            self._advance()
            while self.pos < self.length and self._peek().isdigit():
                self._advance()

        return Token(TokenType.NUMBER, self.source[start:self.pos], line, col)

    def next_token(self) -> Token:
        self._skip_whitespace()

        if self.pos >= self.length:
            return Token(TokenType.EOF, "", self.line, self.col)

        start_line = self.line
        start_col = self.col
        char = self._peek()

        if char.isalpha() or char == "_":
            return self._read_identifier_or_keyword(start_line, start_col)

        if char.isdigit():
            return self._read_number(start_line, start_col)

        if char == ":":
            if self._peek(1) == "=":
                self._advance()
                self._advance()
                return Token(TokenType.ASSIGN, ":=", start_line, start_col)
            self._advance()
            raise LexicalError(self.filename, start_line, start_col, "unexpected character ':'")

        if char in ("+", "-", "*", "/"):
            self._advance()
            return Token(TokenType.OPERATOR, char, start_line, start_col)

        if char == ";":
            self._advance()
            return Token(TokenType.SEMI, ";", start_line, start_col)

        if char == "(":
            self._advance()
            return Token(TokenType.LPAREN, "(", start_line, start_col)

        if char == ")":
            self._advance()
            return Token(TokenType.RPAREN, ")", start_line, start_col)

        if char == ".":
            self._advance()
            return Token(TokenType.DOT, ".", start_line, start_col)

        self._advance()
        raise LexicalError(
            self.filename, start_line, start_col, f"unexpected character '{char}'"
        )