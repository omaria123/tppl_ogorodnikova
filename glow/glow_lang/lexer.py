from .token import Token, TokenType, KEYWORDS
from .errors import LexicalError

HEX_DIGITS = set("0123456789abcdefABCDEF")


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

    def _skip_whitespace_and_comments(self):
        while self.pos < self.length:
            char = self._peek()
            if char in (" ", "\t", "\r", "\n"):
                self._advance()
                continue
            if char == "/" and self._peek(1) == "/":
                while self.pos < self.length and self._peek() not in ("\n", "\r"):
                    self._advance()
                continue
            break

    def _read_integer(self, line: int, col: int) -> Token:
        start = self.pos
        while self.pos < self.length and self._peek().isdigit():
            self._advance()
        return Token(TokenType.INTEGER, self.source[start:self.pos], line, col)

    def _read_word(self, line: int, col: int) -> Token:
        start = self.pos
        while self.pos < self.length:
            c = self._peek()
            if c is not None and (c.isalnum() or c == "_"):
                self._advance()
            else:
                break
        word = self.source[start:self.pos]
        token_type = KEYWORDS.get(word)
        if token_type is None:
            raise LexicalError(self.filename, line, col, f"unknown keyword '{word}'")
        return Token(token_type, word, line, col)

    def _read_color(self, line: int, col: int) -> Token:
        self._advance()  
        start = self.pos
        while self.pos < self.length:
            c = self._peek()
            if c is not None and (c.isalnum() or c == "_"):
                self._advance()
            else:
                break
        hex_part = self.source[start:self.pos]
        if len(hex_part) != 6 or not all(c in HEX_DIGITS for c in hex_part):
            raise LexicalError(
                self.filename, line, col, f"invalid color literal '#{hex_part}'"
            )
        return Token(TokenType.COLOR_LITERAL, f"#{hex_part.upper()}", line, col)

    def next_token(self) -> Token:
        self._skip_whitespace_and_comments()

        if self.pos >= self.length:
            return Token(TokenType.EOF, "", self.line, self.col)

        start_line = self.line
        start_col = self.col
        char = self._peek()

        if char.isdigit():
            return self._read_integer(start_line, start_col)

        if char.isalpha() or char == "_":
            return self._read_word(start_line, start_col)

        if char == "#":
            return self._read_color(start_line, start_col)

        if char == ";":
            self._advance()
            return Token(TokenType.SEMI, ";", start_line, start_col)

        if char == "%":
            self._advance()
            return Token(TokenType.PERCENT, "%", start_line, start_col)

        if char == "{":
            self._advance()
            return Token(TokenType.LBRACE, "{", start_line, start_col)

        if char == "}":
            self._advance()
            return Token(TokenType.RBRACE, "}", start_line, start_col)

        self._advance()
        raise LexicalError(
            self.filename, start_line, start_col, f"unexpected character '{char}'"
        )