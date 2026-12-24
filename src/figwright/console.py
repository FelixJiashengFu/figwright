"""Printing on consoles that cannot show every character.

Python uses the system code page when output goes to a file or a pipe on
Windows. On a Chinese system that is GBK, which has no "²", and a finished
chart ended in a traceback because its caption could not be printed.
"""

from __future__ import annotations

import codecs
import sys
import unicodedata
from collections.abc import Callable

PLAIN = {"−": "-", "–": "-", "—": "-", "×": "x", "≥": ">=", "≤": "<=", "→": "->", "•": "-", "·": "-", "…": "...", "⁄": "/", "±": "+/-"}


def _is_super(ch: str) -> bool:
    return unicodedata.decomposition(ch).startswith("<super>")


def _substitute(text: str, at: int, encoding: str) -> str:
    """The nearest text that ``encoding`` can write for ``text[at]``: "R²" becomes "R2", "10⁵" becomes "10^5"."""

    def fits(value: str) -> bool:
        try:
            value.encode(encoding)
        except UnicodeEncodeError:
            return False
        return True

    ch, before = text[at], text[at - 1] if at else ""
    same = "".join(PLAIN.get(c, c) for c in unicodedata.normalize("NFKC", ch))
    ascii_only = unicodedata.normalize("NFKD", ch).encode("ascii", "ignore").decode()
    out = next((v for v in (same, ascii_only) if v and fits(v)), "?")
    # A raised or stacked digit must not run into the number in front of it.
    if _is_super(ch):
        base = at
        while base and _is_super(text[base - 1]):
            base -= 1
        raised = base < at and not fits(before)  # the caret is already there
        if base and not raised and (text[base - 1].isdecimal() or text[base - 1] in ")]"):
            return "^" + out
    elif out[0].isdigit() and before.isdecimal():
        return " " + out
    return out


def fallback_for(encoding: str) -> Callable[[UnicodeError], tuple[str, int]]:
    """An error handler for one stream. Python names every table-based code page "charmap" in the
    error it raises, so the handler has to know the real encoding from the stream."""

    def handler(exc: UnicodeError) -> tuple[str, int]:
        if not isinstance(exc, UnicodeEncodeError):
            raise exc
        return "".join(_substitute(exc.object, i, encoding) for i in range(exc.start, exc.end)), exc.end

    return handler


def tolerate_code_pages() -> None:
    """Never fail on a character the console cannot show. The encoding itself stays as it is.

    Python already keeps stderr from failing: it writes such a character as an escape there.
    """
    stream = sys.stdout
    if hasattr(stream, "reconfigure") and stream.encoding:
        name = f"figwright-{stream.encoding}"
        codecs.register_error(name, fallback_for(stream.encoding))
        stream.reconfigure(errors=name)
