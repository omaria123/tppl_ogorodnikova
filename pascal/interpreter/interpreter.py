from .lexer import Lexer
from .parser import Parser
from .errors import RuntimeError_
from .nodes import Assign, BinOp, Compound, Node, NoOp, Num, Program, UnaryOp, Var, Print
from .token import TokenType


class Interpreter:
    def __init__(self, filename: str = "<stdin>"):
        self.filename = filename
        self.scopes = []

    def visit(self, node: Node):
        method_name = f"visit_{type(node).__name__}"
        visitor = getattr(self, method_name)
        return visitor(node)

    def visit_Program(self, node: Program) -> dict:
        return self.visit(node.block)

    def visit_Compound(self, node: Compound) -> dict:
        self.scopes.append({})
        for child in node.children:
            self.visit(child)
        return self.scopes.pop()

    def visit_NoOp(self, node: NoOp):
        pass

    def visit_Print(self, node: Print):
        val = self.visit(node.expr)
        print(val)

    def visit_Assign(self, node: Assign):
        var_name = node.left.value
        val = self.visit(node.right)
        for scope in reversed(self.scopes):
            if var_name in scope:
                scope[var_name] = val
                return
        self.scopes[-1][var_name] = val

    def visit_Var(self, node: Var):
        var_name = node.value
        for scope in reversed(self.scopes):
            if var_name in scope:
                return scope[var_name]
        raise RuntimeError_(
            self.filename, node.line, node.col, f"undefined variable '{var_name}'"
        )

    def visit_Num(self, node: Num):
        if "." in node.value:
            return float(node.value)
        return int(node.value)

    def visit_UnaryOp(self, node: UnaryOp):
        val = self.visit(node.operand)
        if node.op.value == "-":
            return -val
        return +val

    def visit_BinOp(self, node: BinOp):
        left = self.visit(node.left)
        right = self.visit(node.right)
        op = node.op.value
        if op == "+":
            return left + right
        if op == "-":
            return left - right
        if op == "*":
            return left * right
        if op == "/":
            if right == 0:
                raise RuntimeError_(
                    self.filename, node.op.line, node.op.col, "division by zero"
                )
            return left / right
        if node.op.type == TokenType.MOD:
            if right == 0:
                raise RuntimeError_(
                    self.filename, node.op.line, node.op.col, "division by zero"
                )
            return left % right

    def interpret(self, source: str) -> dict:
        lexer = Lexer(source, self.filename)
        parser = Parser(lexer)
        tree = parser.parse()
        return self.visit(tree)