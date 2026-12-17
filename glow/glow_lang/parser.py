from .token import TokenType
from .lexer import Lexer
from .errors import SyntaxError_
from .nodes import Program, SetColor, SetBrightness, TurnOn, TurnOff, Wait, Repeat

TOKEN_DISPLAY = {
    TokenType.LEDS: "'leds'",
    TokenType.SET: "'set'",
    TokenType.COLOR: "'color'",
    TokenType.BRIGHTNESS: "'brightness'",
    TokenType.ALL: "'all'",
    TokenType.ON: "'on'",
    TokenType.OFF: "'off'",
    TokenType.WAIT: "'wait'",
    TokenType.REPEAT: "'repeat'",
    TokenType.MS: "'ms'",
    TokenType.S: "'s'",
    TokenType.INTEGER: "integer",
    TokenType.COLOR_LITERAL: "color literal",
    TokenType.SEMI: "';'",
    TokenType.PERCENT: "'%'",
    TokenType.LBRACE: "'{'",
    TokenType.RBRACE: "'}'",
    TokenType.EOF: "end of file",
}

STATEMENT_STARTS = {
    TokenType.SET,
    TokenType.ON,
    TokenType.OFF,
    TokenType.WAIT,
    TokenType.REPEAT,
}


class Parser:
    def __init__(self, lexer: Lexer):
        self.lexer = lexer
        self.filename = lexer.filename
        self.current_token = self.lexer.next_token()

    def _eat(self, token_type: TokenType):
        if self.current_token.type == token_type:
            tok = self.current_token
            self.current_token = self.lexer.next_token()
            return tok
        expected = TOKEN_DISPLAY[token_type]
        raise SyntaxError_(
            self.filename,
            self.current_token.line,
            self.current_token.col,
            f"expected {expected}",
        )

    def program(self) -> Program:
        leds_tok = self._eat(TokenType.LEDS)
        count_tok = self._eat(TokenType.INTEGER)
        self._eat(TokenType.SEMI)

        statements = []
        while self.current_token.type != TokenType.EOF:
            statements.append(self.statement())

        return Program(int(count_tok.value), statements, leds_tok.line, leds_tok.col)

    def statement(self):
        tok = self.current_token
        if tok.type == TokenType.SET:
            return self.set_statement()
        if tok.type == TokenType.ON:
            return self.turn_on()
        if tok.type == TokenType.OFF:
            return self.turn_off()
        if tok.type == TokenType.WAIT:
            return self.wait_statement()
        if tok.type == TokenType.REPEAT:
            return self.repeat_statement()

        msg = (
            "unexpected end of file"
            if tok.type == TokenType.EOF
            else f"unexpected token '{tok.value}'"
        )
        raise SyntaxError_(self.filename, tok.line, tok.col, msg)

    def target(self):
        tok = self.current_token
        if tok.type == TokenType.ALL:
            self._eat(TokenType.ALL)
            return "all"
        if tok.type == TokenType.INTEGER:
            self._eat(TokenType.INTEGER)
            return int(tok.value)
        raise SyntaxError_(self.filename, tok.line, tok.col, "expected 'all' or integer")

    def set_statement(self):
        start_tok = self._eat(TokenType.SET)
        tgt = self.target()

        if self.current_token.type == TokenType.COLOR:
            self._eat(TokenType.COLOR)
            color_tok = self._eat(TokenType.COLOR_LITERAL)
            self._eat(TokenType.SEMI)
            return SetColor(tgt, color_tok.value, start_tok.line, start_tok.col)

        if self.current_token.type == TokenType.BRIGHTNESS:
            self._eat(TokenType.BRIGHTNESS)
            val_tok = self._eat(TokenType.INTEGER)
            self._eat(TokenType.PERCENT)
            self._eat(TokenType.SEMI)
            return SetBrightness(tgt, int(val_tok.value), start_tok.line, start_tok.col)

        raise SyntaxError_(
            self.filename,
            self.current_token.line,
            self.current_token.col,
            "expected 'color' or 'brightness'",
        )

    def turn_on(self):
        start_tok = self._eat(TokenType.ON)
        tgt = self.target()
        self._eat(TokenType.SEMI)
        return TurnOn(tgt, start_tok.line, start_tok.col)

    def turn_off(self):
        start_tok = self._eat(TokenType.OFF)
        tgt = self.target()
        self._eat(TokenType.SEMI)
        return TurnOff(tgt, start_tok.line, start_tok.col)

    def wait_statement(self):
        start_tok = self._eat(TokenType.WAIT)
        dur_tok = self._eat(TokenType.INTEGER)

        if self.current_token.type in (TokenType.MS, TokenType.S):
            unit_tok = self._eat(self.current_token.type)
        else:
            raise SyntaxError_(
                self.filename,
                self.current_token.line,
                self.current_token.col,
                "expected 'ms' or 's'",
            )

        self._eat(TokenType.SEMI)
        return Wait(int(dur_tok.value), unit_tok.value, start_tok.line, start_tok.col)

    def repeat_statement(self):
        start_tok = self._eat(TokenType.REPEAT)
        count_tok = self._eat(TokenType.INTEGER)
        self._eat(TokenType.LBRACE)

        body = []
        while self.current_token.type in STATEMENT_STARTS:
            body.append(self.statement())

        self._eat(TokenType.RBRACE)
        return Repeat(int(count_tok.value), body, start_tok.line, start_tok.col)

    def parse(self) -> Program:
        return self.program()