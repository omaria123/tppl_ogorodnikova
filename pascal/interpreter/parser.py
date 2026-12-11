from .token import TokenType
from .lexer import Lexer
from .errors import SyntaxError_
from .nodes import Assign, BinOp, Compound, Node, NoOp, Num, Program, UnaryOp, Var, Print

TOKEN_DISPLAY = {
    TokenType.BEGIN: "'BEGIN'",
    TokenType.END: "'END'",
    TokenType.PRINT: "'PRINT'",
    TokenType.MOD: "'MOD'",
    TokenType.ID: "identifier",
    TokenType.NUMBER: "number",
    TokenType.OPERATOR: "operator",
    TokenType.ASSIGN: "':='",
    TokenType.SEMI: "';'",
    TokenType.LPAREN: "'('",
    TokenType.RPAREN: "')'",
    TokenType.DOT: "'.'",
    TokenType.EOF: "end of file",
}


class Parser:
    def __init__(self, lexer: Lexer):
        self.lexer = lexer
        self.filename = lexer.filename
        self.current_token = self.lexer.next_token()

    def _eat(self, token_type: TokenType):
        if self.current_token.type == token_type:
            self.current_token = self.lexer.next_token()
        else:
            expected = TOKEN_DISPLAY[token_type]
            raise SyntaxError_(
                self.filename,
                self.current_token.line,
                self.current_token.col,
                f"expected {expected}",
            )

    def program(self) -> Program:
        block = self.complex_statement()
        self._eat(TokenType.DOT)
        if self.current_token.type != TokenType.EOF:
            raise SyntaxError_(
                self.filename,
                self.current_token.line,
                self.current_token.col,
                f"unexpected token '{self.current_token.value}'",
            )
        return Program(block)

    def complex_statement(self) -> Compound:
        begin_token = self.current_token
        self._eat(TokenType.BEGIN)
        nodes = self.statement_list()
        if self.current_token.type in (TokenType.ID, TokenType.BEGIN, TokenType.PRINT):
            raise SyntaxError_(
                self.filename,
                self.current_token.line,
                self.current_token.col,
                "expected ';'",
            )
        self._eat(TokenType.END)
        return Compound(nodes, begin_token.line, begin_token.col)

    def statement_list(self) -> list:
        node = self.statement()
        results = [node]
        while self.current_token.type == TokenType.SEMI:
            self._eat(TokenType.SEMI)
            results.append(self.statement())
        return results

    def statement(self) -> Node:
        if self.current_token.type == TokenType.BEGIN:
            return self.complex_statement()
        if self.current_token.type == TokenType.ID:
            return self.assignment()
        if self.current_token.type == TokenType.PRINT:
            return self.print_statement()
        return self.empty()

    def print_statement(self) -> Print:
        token = self.current_token
        self._eat(TokenType.PRINT)
        expr_node = self.expr()
        return Print(expr_node, token.line, token.col)

    def assignment(self) -> Assign:
        left = self.variable()
        op = self.current_token
        self._eat(TokenType.ASSIGN)
        right = self.expr()
        return Assign(left, op, right)

    def variable(self) -> Var:
        token = self.current_token
        self._eat(TokenType.ID)
        return Var(token)

    def empty(self) -> NoOp:
        return NoOp(self.current_token.line, self.current_token.col)

    def expr(self) -> Node:
        node = self.term()
        while (
            self.current_token.type == TokenType.OPERATOR
            and self.current_token.value in ("+", "-")
        ):
            op = self.current_token
            self._eat(TokenType.OPERATOR)
            node = BinOp(node, op, self.term())
        return node

    def term(self) -> Node:
        node = self.factor()
        while (
            self.current_token.type == TokenType.OPERATOR
            and self.current_token.value in ("*", "/") or 
            self.current_token.type == TokenType.MOD
        ):
            op = self.current_token
            self._eat(op.type)
            node = BinOp(node, op, self.factor())
        return node

    def factor(self) -> Node:
        token = self.current_token
        if token.type == TokenType.OPERATOR and token.value in ("+", "-"):
            self._eat(TokenType.OPERATOR)
            return UnaryOp(token, self.factor())
        if token.type == TokenType.NUMBER:
            self._eat(TokenType.NUMBER)
            return Num(token)
        if token.type == TokenType.LPAREN:
            self._eat(TokenType.LPAREN)
            node = self.expr()
            self._eat(TokenType.RPAREN)
            return node
        if token.type == TokenType.ID:
            return self.variable()

        msg = (
            "unexpected end of file"
            if token.type == TokenType.EOF
            else f"unexpected token '{token.value}'"
        )
        raise SyntaxError_(self.filename, token.line, token.col, msg)

    def parse(self) -> Program:
        return self.program()