"""JSON-like config parser with dialect-controlled extensions."""

from __future__ import annotations

from .semantics import SemanticParams

_LOOSE_BOOL = {
    "true": True, "false": False,
    "yes": True, "no": False,
    "on": True, "off": False,
    "1": True, "0": False,
}


class ParseError(Exception):
    pass


class _Parser:
    def __init__(self, src: str, params: SemanticParams):
        self.src = src
        self.p = params
        self.i = 0
        self.n = len(src)

    def parse(self):
        self._skip_ws()
        v = self._value()
        self._skip_ws()
        if self.i < self.n:
            raise ParseError("trailing input")
        return v

    def _peek(self) -> str | None:
        return self.src[self.i] if self.i < self.n else None

    def _advance(self, n: int = 1):
        self.i += n

    def _skip_ws_and_comments(self):
        while self.i < self.n:
            c = self.src[self.i]
            if c in " \t\r\n":
                self._advance()
                continue
            if self.p.comments == "hash" and c == "#":
                while self.i < self.n and self.src[self.i] != "\n":
                    self._advance()
                continue
            if self.p.comments == "slash" and c == "/" and self.i + 1 < self.n and self.src[self.i + 1] == "/":
                self._advance(2)
                while self.i < self.n and self.src[self.i] != "\n":
                    self._advance()
                continue
            break

    def _skip_ws(self):
        self._skip_ws_and_comments()

    def _value(self):
        self._skip_ws()
        c = self._peek()
        if c is None:
            raise ParseError("unexpected end")
        if c == "{":
            return self._object()
        if c == "[":
            return self._array()
        if c == '"':
            return self._string()
        if c in "-0123456789":
            return self._number()
        return self._keyword()

    def _object(self):
        self._advance()
        out: dict = {}
        self._skip_ws()
        if self._peek() == "}":
            self._advance()
            return out
        while True:
            self._skip_ws()
            if self._peek() != '"':
                raise ParseError("expected string key")
            key = self._string()
            if self.p.key_case == "lowercase":
                key = key.lower()
            self._skip_ws()
            if self._peek() != ":":
                raise ParseError("expected colon")
            self._advance()
            val = self._value()
            if key in out:
                if self.p.duplicate_keys == "error":
                    raise ParseError("duplicate key")
                if self.p.duplicate_keys == "first_wins":
                    pass
                else:
                    out[key] = val
            else:
                out[key] = val
            self._skip_ws()
            c = self._peek()
            if c == "}":
                self._advance()
                return out
            if c != ",":
                raise ParseError("expected comma or }")
            self._advance()
            self._skip_ws()
            if self._peek() == "}":
                if self.p.trailing_comma == "allow":
                    self._advance()
                    return out
                raise ParseError("trailing comma")

    def _array(self):
        self._advance()
        out: list = []
        self._skip_ws()
        if self._peek() == "]":
            self._advance()
            return out
        while True:
            out.append(self._value())
            self._skip_ws()
            c = self._peek()
            if c == "]":
                self._advance()
                return out
            if c != ",":
                raise ParseError("expected comma or ]")
            self._advance()
            self._skip_ws()
            if self._peek() == "]":
                if self.p.trailing_comma == "allow":
                    self._advance()
                    return out
                raise ParseError("trailing comma")

    def _string(self):
        self._advance()
        buf = []
        while self.i < self.n:
            c = self.src[self.i]
            if c == '"':
                self._advance()
                return "".join(buf)
            if c == "\\":
                if self.i + 1 >= self.n:
                    raise ParseError("bad escape")
                nxt = self.src[self.i + 1]
                esc = {"n": "\n", "t": "\t", '"': '"', "\\": "\\"}.get(nxt)
                if esc is None:
                    raise ParseError("bad escape")
                buf.append(esc)
                self._advance(2)
                continue
            buf.append(c)
            self._advance()
        raise ParseError("unterminated string")

    def _number(self):
        start = self.i
        if self.src[self.i] == "-":
            self._advance()
        while self.i < self.n and self.src[self.i].isdigit():
            self._advance()
        if self.i < self.n and self.src[self.i] == ".":
            self._advance()
            while self.i < self.n and self.src[self.i].isdigit():
                self._advance()
        text = self.src[start:self.i]
        if "." in text:
            return float(text)
        return int(text)

    def _keyword(self):
        start = self.i
        while self.i < self.n and self.src[self.i].isalpha():
            self._advance()
        word = self.src[start:self.i]
        if word == "null":
            return None
        if word == "true":
            return True
        if word == "false":
            return False
        if self.p.bool_strings == "loose" and word in _LOOSE_BOOL:
            return _LOOSE_BOOL[word]
        raise ParseError(f"unknown keyword {word!r}")


def parse(src: str, params: SemanticParams):
    return _Parser(src, params).parse()
