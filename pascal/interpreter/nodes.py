from .token import Token


class Node:
    def __init__(self, line: int = 1, col: int = 1):
        self.line = line
        self.col = col


class Program(Node):
    def __init__(self, block: Node):
        super().__init__(block.line, block.col)
        self.block = block


class Compound(Node):
    def __init__(self, children: list, line: int, col: int):
        super().__init__(line, col)
        self.children = children


class Assign(Node):
    def __init__(self, left: "Var", op: Token, right: Node):
        super().__init__(left.line, left.col)
        self.left = left
        self.op = op
        self.right = right


class Var(Node):
    def __init__(self, token: Token):
        super().__init__(token.line, token.col)
        self.token = token
        self.value = token.value


class NoOp(Node):
    pass


class Num(Node):
    def __init__(self, token: Token):
        super().__init__(token.line, token.col)
        self.token = token
        self.value = token.value


class BinOp(Node):
    def __init__(self, left: Node, op: Token, right: Node):
        super().__init__(left.line, left.col)
        self.left = left
        self.op = op
        self.right = right


class UnaryOp(Node):
    def __init__(self, op: Token, operand: Node):
        super().__init__(op.line, op.col)
        self.op = op
        self.operand = operand

class Print(Node):
    def __init__(self, expr: Node,  line: int, col: int):
        super().__init__(line, col)
        self.expr = expr