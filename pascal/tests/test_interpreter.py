import sys
import pytest
from interpreter import Interpreter, LexicalError, SyntaxError_, RuntimeError_
from interpreter.cli import main
from interpreter.lexer import Lexer
from interpreter.token import Token, TokenType


def run_pas(code: str, filename: str = "input.txt") -> dict:
    return Interpreter(filename).interpret(code)


class TestPascalExamples:
    def test_example_1_empty_program(self):
        assert run_pas("BEGIN\nEND.") == {}

    def test_example_2_arithmetic(self):
        code = """
        BEGIN
          x := 2 + 3 * (2 + 3);
          y := 2 / 2 - 2 + 3 * ((1 + 1) + (1 + 1));
        END.
        """
        res = run_pas(code)
        assert res == {"x": 17, "y": 11.0}
        assert isinstance(res["x"], int)
        assert isinstance(res["y"], float)

    def test_example_3_nested_block(self):
        code = """
        BEGIN
          y := 2;
          BEGIN
            a := 3;
            a := a;
            b := 10 + a + 10 * y / 4;
            c := a - b
          END;
          x := 11;
        END.
        """
        assert run_pas(code) == {"x": 11, "y": 2}

    def test_example_4_unary_and_division(self):
        code = """
        BEGIN
          a := -7 / 2;
          b := +3 * -2;
        END.
        """
        res = run_pas(code)
        assert res == {"a": -3.5, "b": -6}
        assert isinstance(res["b"], int)

    def test_example_5_floats(self):
        code = """
        BEGIN
          a := 1.5;
          b := a * 2;
          c := 1 / 4;
          d := a + 1;
          e := 4 / 2
        END.
        """
        res = run_pas(code)
        assert res == {"a": 1.5, "b": 3.0, "c": 0.25, "d": 2.5, "e": 2.0}
        assert all(isinstance(v, float) for v in res.values())

    def test_example_6_outer_scope_update(self):
        code = """
        BEGIN
          x := 1;
          BEGIN
            x := x + 1;
            y := 10
          END;
          z := x
        END.
        """
        assert run_pas(code) == {"x": 2, "z": 2}


class TestLexerAndGrammar:
    def test_token_repr(self):
        tok = Token(TokenType.ID, "x", 1, 1)
        assert repr(tok) == "Token(ID, 'x', 1:1)"

    def test_lexer_id_at_eof(self):
        tok = Lexer("var_1").next_token()
        assert tok.type == TokenType.ID
        assert tok.value == "var_1"

    def test_case_insensitivity_and_sensitivity(self):
        code = "begin x := 1; X := 2; EnD."
        assert run_pas(code) == {"X": 2, "x": 1}

    def test_empty_statements_with_semicolons(self):
        code = "BEGIN ; ; x := 1 ; ; END."
        assert run_pas(code) == {"x": 1}

    def test_dot_rules_in_numbers(self):
        code = "BEGIN x := 5 END."
        assert run_pas(code) == {"x": 5}

        with pytest.raises(SyntaxError_):
            run_pas("BEGIN x := .5 END.")

        with pytest.raises(SyntaxError_):
            run_pas("BEGIN x := 5. END.")


class TestErrors:
    def test_example_7_undefined_variable(self):
        code = "BEGIN\n    x := y + 1\nEND."
        with pytest.raises(RuntimeError_) as exc:
            run_pas(code, "input.txt")
        assert str(exc.value) == "input.txt:2:10: runtime: undefined variable 'y'"

    def test_example_8_division_by_zero(self):
        code = "BEGIN\n    x := 1 / 0\nEND."
        with pytest.raises(RuntimeError_) as exc:
            run_pas(code, "input.txt")
        assert str(exc.value) == "input.txt:2:12: runtime: division by zero"

    def test_example_9_missing_semicolon(self):
        code = "BEGIN\n    x := 1\n    y := 2\nEND."
        with pytest.raises(SyntaxError_) as exc:
            run_pas(code, "input.txt")
        assert str(exc.value) == "input.txt:3:5: syntax: expected ';'"
    
    def test_syntax_missing_end_after_number(self):
        with pytest.raises(SyntaxError_) as exc:
            run_pas("BEGIN x := 5", "test.pas")
        assert "expected 'END'" in str(exc.value)
        
    def test_lexical_unexpected_char(self):
        with pytest.raises(LexicalError) as exc:
            run_pas("BEGIN x := 1 @ 2 END.", "test.pas")
        assert str(exc.value) == "test.pas:1:14: lexical: unexpected character '@'"

    def test_lexical_lone_colon(self):
        with pytest.raises(LexicalError) as exc:
            run_pas("BEGIN x : 1 END.", "test.pas")
        assert str(exc.value) == "test.pas:1:9: lexical: unexpected character ':'"

    def test_syntax_premature_eof(self):
        with pytest.raises(SyntaxError_) as exc:
            run_pas("BEGIN x := ", "test.pas")
        assert str(exc.value) == "test.pas:1:12: syntax: unexpected end of file"

    def test_syntax_missing_dot(self):
        with pytest.raises(SyntaxError_) as exc:
            run_pas("BEGIN END", "test.pas")
        assert "expected '.'" in str(exc.value)

    def test_syntax_tokens_after_dot(self):
        with pytest.raises(SyntaxError_) as exc:
            run_pas("BEGIN END. x := 1", "test.pas")
        assert "unexpected token 'x'" in str(exc.value)

    def test_syntax_bad_factor(self):
        with pytest.raises(SyntaxError_) as exc:
            run_pas("BEGIN x := ; END.", "test.pas")
        assert "unexpected token ';'" in str(exc.value)


class TestCLI:
    def test_cli_success(self, tmp_path, capsys):
        f = tmp_path / "prog.pas"
        f.write_text("BEGIN\n  b := 2.0;\n  a := 1\nEND.", encoding="utf-8")
        assert main([str(f)]) == 0
        captured = capsys.readouterr()
        assert captured.out.strip() == '{"a": 1, "b": 2.0}'
        assert captured.err == ""

    def test_cli_sys_argv(self, tmp_path, monkeypatch, capsys):
        f = tmp_path / "prog.pas"
        f.write_text("BEGIN a := 10 END.", encoding="utf-8")
        monkeypatch.setattr(sys, "argv", ["main.py", str(f)])
        assert main() == 0
        assert capsys.readouterr().out.strip() == '{"a": 10}'

    def test_cli_error(self, tmp_path, capsys):
        f = tmp_path / "err.pas"
        f.write_text("BEGIN x := 1 / 0 END.", encoding="utf-8")
        assert main([str(f)]) == 1
        captured = capsys.readouterr()
        assert captured.out == ""
        assert "runtime: division by zero" in captured.err

    def test_cli_no_args(self, capsys):
        assert main([]) == 1
        assert "Usage:" in capsys.readouterr().err

    def test_cli_file_not_found(self, capsys):
        assert main(["missing.pas"]) == 1
        assert "Error reading file" in capsys.readouterr().err