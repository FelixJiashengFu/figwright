"""Printing on consoles that cannot show every character.

Python uses the system code page when output goes to a file or a pipe on
Windows. On a Chinese system that is GBK, which has no "²", and a finished
chart ended in a traceback because its caption could not be printed.
"""

from __future__ import annotations

import codecs
import sys
import unicodedata

PLAIN = {"−": "-", "–": "-", "—": "-", "×": "x", "≥": ">=", "≤": "<=", "→": "->", "•": "-", "·": "-", "…": "..."}


def _closest(exc: UnicodeError) -> tuple[str, int]:
    """The nearest text the encoding can write: "R²" becomes "R2"."""
    if not isinstance(exc, UnicodeEncodeError):
        raise exc
    out = []
    for ch in exc.object[exc.start:exc.end]:
        for text in (unicodedata.normalize("NFKC", ch), PLAIN.get(ch, ""), unicodedata.normalize("NFKD", ch).encode("ascii", "ignore").decode()):
            try:
                text.encode(exc.encoding)
            except UnicodeEncodeError:
                continue
            if text:
                out.append(text)
                break
        else:
            out.append("?")
    return "".join(out), exc.end


codecs.register_error("figwright", _closest)


def tolerate_code_pages() -> None:
    """Never fail on a character the console cannot show. The encoding itself stays as it is."""
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="figwright")
