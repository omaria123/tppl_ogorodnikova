import os
import sys
import pytest

from glow_lang import Interpreter, LexicalError, SyntaxError_, SemanticError, DeviceError
from glow_lang.backend import SimulationBackend, DeviceBackend, DeviceTransport, PosixSerialTransport, LedState
from glow_lang.cli import main
from glow_lang.lexer import Lexer
from glow_lang.token import TokenType


class FakeTransport(DeviceTransport):
    def __init__(self, response="OK"):
        self.response = response
        self.connected = False
        self.closed = False
        self.frames = []

    def connect(self):
        self.connected = True

    def send_frame(self, frame: str) -> str:
        self.frames.append(frame)
        return self.response

    def close(self):
        self.closed = True


def run_sim(code: str, filename: str = "prog.glow") -> SimulationBackend:
    backend = SimulationBackend()
    Interpreter(filename, backend=backend).interpret(code)
    return backend


class TestLexer:
    def test_tokenize_valid_program(self):
        code = """
        // Комментарий
        leds 8;
        set all color #ff00aa;
        set 0 brightness 50%;
        wait 500ms;
        wait 1s;
        """
        lexer = Lexer(code)
        tokens = []
        while True:
            tok = lexer.next_token()
            tokens.append(tok)
            if tok.type == TokenType.EOF:
                break

        types = [t.type for t in types_list(tokens)]
        assert types == [
            TokenType.LEDS, TokenType.INTEGER, TokenType.SEMI,
            TokenType.SET, TokenType.ALL, TokenType.COLOR, TokenType.COLOR_LITERAL, TokenType.SEMI,
            TokenType.SET, TokenType.INTEGER, TokenType.BRIGHTNESS, TokenType.INTEGER, TokenType.PERCENT, TokenType.SEMI,
            TokenType.WAIT, TokenType.INTEGER, TokenType.MS, TokenType.SEMI,
            TokenType.WAIT, TokenType.INTEGER, TokenType.S, TokenType.SEMI,
            TokenType.EOF,
        ]
        assert "Token(LEDS, 'leds'" in repr(tokens[0])

    @pytest.mark.parametrize(
        "bad_code, expected_msg",
        [
            ("leds 1; @", "unexpected character '@'"),
            ("leds 1; /", "unexpected character '/'"),
            ("LEDS 1;", "unknown keyword 'LEDS'"),
            ("leds 1; set 0 color #FF00;", "invalid color literal '#FF00'"),
            ("leds 1; set 0 color #GGGGGG;", "invalid color literal '#GGGGGG'"),
            ("leds 1; set 0 color #1234567;", "invalid color literal '#1234567'"),
        ],
    )
    def test_lexical_errors(self, bad_code, expected_msg):
        with pytest.raises(LexicalError) as exc:
            run_sim(bad_code, "err.glow")
        assert expected_msg in str(exc.value)


def types_list(tokens):
    return tokens


class TestParserAndSyntaxErrors:
    @pytest.mark.parametrize(
        "bad_code, expected_part",
        [
            ("set all color #FF0000;", "expected 'leds'"),
            ("leds 1; set all on #FF0000;", "expected 'color' or 'brightness'"),
            ("leds 1; set color #FF0000;", "expected 'all' or integer"),
            ("leds 1; wait 500hours;", "unknown keyword"),  # лексическая ошибка
            ("leds 1; wait 500;", "expected 'ms' or 's'"),
            ("leds 1; repeat 2 { on 0;", "expected '}'"),
            ("leds 1; unknown", "unknown keyword"),
            ("leds 1; ;", "unexpected token ';'"),
            ("leds 1; on 0; }", "unexpected token '}'"),
        ],
    )
    def test_syntax_and_token_errors(self, bad_code, expected_part):
        with pytest.raises((SyntaxError_, LexicalError)) as exc:
            run_sim(bad_code, "bad.glow")
        assert expected_part in str(exc.value)

    def test_syntax_eof_in_statement(self):
        with pytest.raises(SyntaxError_) as exc:
            run_sim("leds 1; set", "eof.glow")
        assert "eof.glow:1:12: syntax:" in str(exc.value)


class TestSemanticAnalysis:
    def test_nonexistent_led_and_bad_brightness(self):
        code = "leds 3;\nset 5 brightness 150%;"
        with pytest.raises(SemanticError) as exc:
            run_sim(code)
        err_text = str(exc.value)
        assert "Строка 2: индекс светодиода 5 вне диапазона 0..2" in err_text
        assert "Строка 2: яркость 150% вне диапазона 0-100%" in err_text

    def test_zero_leds(self):
        with pytest.raises(SemanticError) as exc:
            run_sim("leds 0;")
        assert "должно быть положительным" in str(exc.value)

    def test_excessive_wait_duration(self):
        with pytest.raises(SemanticError) as exc:
            run_sim("leds 1; wait 120s;")
        assert "превышает предел" in str(exc.value)

    def test_repeat_zero_body_is_checked(self):
        code = "leds 2;\nrepeat 0 {\n  on 5;\n}"
        with pytest.raises(SemanticError) as exc:
            run_sim(code)
        assert "Строка 3: индекс светодиода 5 вне диапазона 0..1" in str(exc.value)


class TestSimulationExecution:
    def test_prompt_trace_example(self):
        code = """
        leds 1;
        set 0 color #FF0000;
        on 0;
        wait 500ms;
        off 0;
        """
        sim = run_sim(code)
        assert sim.trace == [
            "0ms: LED 0 off, color #000000, brightness 100%",
            "0ms: LED 0 off, color #FF0000, brightness 100%",
            "0ms: LED 0 on, color #FF0000, brightness 100%",
            "500ms: LED 0 off, color #FF0000, brightness 100%",
        ]
        assert sim.time_ms == 500
        #assert "Время завершения программы 500 ms." in sim.format_output()

    def test_color_and_brightness_preserved_after_off_and_on(self):
        code = """
        leds 1;
        set 0 color #00FF00;
        set 0 brightness 50%;
        on 0;
        off 0;
        on 0;
        """
        sim = run_sim(code)
        assert sim.trace[-1] == "0ms: LED 0 on, color #00FF00, brightness 50%"

    def test_repeat_zero_and_nested_loops(self):
        code = """
        leds 1;
        repeat 0 {
            on 0;
            wait 1s;
        }
        repeat 2 {
            repeat 3 {
                wait 100ms;
            }
        }
        """
        sim = run_sim(code)
        assert sim.time_ms == 600
        assert len(sim.trace) == 1  

    def test_time_accumulation_ms_and_s(self):
        code = """
        leds 8;
        set all color #FF0000;
        set all brightness 50%;
        repeat 3 {
            on all;
            wait 500ms;
            off all;
            wait 1s;
        }
        """
        sim = run_sim(code)
        assert sim.time_ms == 4500

    def test_apply_to_all(self):
        code = """
        leds 3;
        set all color #00AAFF;
        set all brightness 80%;
        on all;
        off all;
        """
        sim = run_sim(code)
        assert sim.trace[-3:] == [
            "0ms: LED 0 off, color #00AAFF, brightness 80%",
            "0ms: LED 1 off, color #00AAFF, brightness 80%",
            "0ms: LED 2 off, color #00AAFF, brightness 80%",
        ]


class TestDeviceBackend:
    def test_effective_hex_and_brightness_ceil(self):
        led = LedState()
        assert led.effective_hex() == "000000"
        led.is_on = True
        led.color = "#FF0000"
        led.brightness = 50
        assert led.effective_hex() == "800000"

    def test_device_protocol_frames(self):
        code = """
        leds 1;
        set 0 color #FF0000;
        on 0;
        wait 50ms;
        off 0;
        """
        transport = FakeTransport("OK")
        sleeps = []
        backend = DeviceBackend(transport, sleep_fn=sleeps.append, verbose=True)
        Interpreter("dev.glow", backend=backend).interpret(code)

        assert transport.connected is True
        assert transport.closed is True
        assert sleeps == [0.05]
        assert len(transport.frames) == 4
        assert transport.frames[0] == "F" + "000000" * 8
        assert transport.frames[2] == "F" + "FF0000" + "000000" * 7
        assert transport.frames[3] == "F" + "000000" * 8

    def test_device_error_response(self):
        transport = FakeTransport("ERR")
        backend = DeviceBackend(transport, sleep_fn=lambda _: None)
        with pytest.raises(DeviceError, match="responded with 'ERR'"):
            Interpreter("dev.glow", backend=backend).interpret("leds 1;")
        assert transport.closed is True

    def test_device_too_many_leds(self):
        transport = FakeTransport("OK")
        backend = DeviceBackend(transport, sleep_fn=lambda _: None)
        with pytest.raises(DeviceError, match="at most 8 LEDs"):
            Interpreter("dev.glow", backend=backend).interpret("leds 10;")

    def test_posix_serial_transport_with_pipe(self):
        r_fd, w_fd = os.pipe()
        os.write(w_fd, b"READY\nOK\n")
        transport = PosixSerialTransport("/dev/null", timeout=0.5)
        transport.fd = r_fd
        assert transport._readline() == "READY"
        assert transport._readline() == "OK"
        os.close(w_fd)
        transport.close()

    def test_posix_serial_transport_connect_and_send(self, monkeypatch):
        r_in, w_in = os.pipe()
        r_out, w_out = os.pipe()
        os.write(w_in, b"READY\r\nOK\n")

        real_write = os.write  
        monkeypatch.setattr(os, "open", lambda path, flags: r_in)
        monkeypatch.setattr(os, "write", lambda fd, data: real_write(w_out, data))
        monkeypatch.setattr("glow_lang.backend.time.sleep", lambda _: None)

        transport = PosixSerialTransport("/dev/pts/99", timeout=0.05)
        transport.connect()
        resp = transport.send_frame("F" + "000000" * 8)
        assert resp == "OK"

        assert transport._readline() == ""

        transport.timeout = 0.0
        assert transport._readline() == ""

        transport.timeout = 0.05
        os.close(w_in)
        assert transport._readline() == ""

        transport.close()
        os.close(r_out)
        os.close(w_out)

    def test_posix_serial_transport_write_error(self, monkeypatch):
        def broken_write(fd, data):
            raise OSError("broken pipe")

        monkeypatch.setattr(os, "write", broken_write)
        transport = PosixSerialTransport("/dev/pts/99")
        transport.fd = 123
        with pytest.raises(DeviceError, match="Write error"):
            transport.send_frame("F" + "000000" * 8)


class TestCLI:
    def test_cli_simulation_success(self, tmp_path, capsys):
        f = tmp_path / "demo.glow"
        f.write_text("leds 1;\non 0;\nwait 100ms;", encoding="utf-8")
        assert main([str(f)]) == 0
        out = capsys.readouterr().out
        assert "0ms: LED 0 on" in out
        assert "100ms: LED 0 on" not in out
        #assert "Время завершения программы 100 ms." in out

    def test_cli_device_mode_port_error(self, tmp_path, capsys):
        f = tmp_path / "demo.glow"
        f.write_text("leds 1;", encoding="utf-8")
        assert main([str(f), "--port", "/dev/non_existent_port_999"]) == 1
        assert "Couldn't open" in capsys.readouterr().err

    def test_cli_file_not_found(self, capsys):
        assert main(["missing.glow"]) == 1
        assert "Error reading file" in capsys.readouterr().err

    def test_cli_bad_args(self):
        assert main([]) == 2