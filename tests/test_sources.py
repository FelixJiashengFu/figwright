"""Source extraction from uploaded documents, including bounded ZIP decompression."""

from __future__ import annotations

import io
import struct
import zipfile

import pytest

from figwright import sources

_DOCX_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"


def _make_docx(xml_bytes: bytes, *, forged_file_size: int | None = None) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("word/document.xml", xml_bytes)
    raw = bytearray(buf.getvalue())
    if forged_file_size is not None:
        cd_pos = raw.index(b"PK\x01\x02")
        struct.pack_into("<I", raw, 22, forged_file_size)
        struct.pack_into("<I", raw, cd_pos + 24, forged_file_size)
    return bytes(raw)


def test_valid_docx_extracts_paragraphs():
    xml = (
        f'<w:document xmlns:w="{_DOCX_NS}">'
        "<w:body><w:p><w:r><w:t>Hello</w:t><w:tab/><w:t>world</w:t></w:r></w:p>"
        "<w:p><w:r><w:t>Second line</w:t></w:r></w:p></w:body></w:document>"
    ).encode()
    text, notes = sources.extract_text("paper.docx", _make_docx(xml))
    assert text == "Hello\tworld\nSecond line"
    assert notes == []


def test_oversized_docx_header_is_rejected_fast(monkeypatch):
    monkeypatch.setattr(sources, "MAX_UNZIPPED", 1024)
    data = _make_docx(b"A" * 2048)
    with pytest.raises(sources.SourceError, match="too large to read"):
        sources.extract_text("big.docx", data)


def test_forged_header_docx_is_rejected_without_reading_full_stream(monkeypatch):
    monkeypatch.setattr(sources, "MAX_UNZIPPED", 128 * 1024)
    # 2 MiB deflate stream with header file_size forged down to 1024 bytes.
    data = _make_docx(b"A" * (2 * 1024 * 1024), forged_file_size=1024)

    bytes_read = 0
    real_open = zipfile.ZipFile.open

    def tracking_open(self, name, mode="r", pwd=None, *, force_zip64=False):
        stream = real_open(self, name, mode, pwd, force_zip64=force_zip64)
        real_read = stream.read

        def counted_read(n=-1):
            nonlocal bytes_read
            chunk = real_read(n)
            bytes_read += len(chunk)
            return chunk

        stream.read = counted_read
        return stream

    monkeypatch.setattr(zipfile.ZipFile, "open", tracking_open)
    with pytest.raises(sources.SourceError):
        sources.extract_text("forged.docx", data)
    assert bytes_read <= sources.MAX_UNZIPPED + 1


def test_stream_overrun_docx_is_rejected_at_max_unzipped(monkeypatch):
    monkeypatch.setattr(sources, "MAX_UNZIPPED", 128 * 1024)
    data = _make_docx(b"<w:document/>")

    bytes_read = 0

    class OverrunStream(io.BytesIO):
        def read(self, size=-1):
            nonlocal bytes_read
            chunk = super().read(size)
            bytes_read += len(chunk)
            return chunk

    monkeypatch.setattr(
        zipfile.ZipFile,
        "open",
        lambda self, name, *args, **kwargs: OverrunStream(b"A" * (1024 * 1024)),
    )
    with pytest.raises(sources.SourceError, match="too large to read"):
        sources.extract_text("overrun.docx", data)
    assert bytes_read == sources.MAX_UNZIPPED + 1


def test_corrupted_docx_deflate_stream_raises_source_error():
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("word/document.xml", b"A" * 4096)
    raw = bytearray(buf.getvalue())
    # Corrupt compressed payload bytes right after the local file header + filename.
    data_offset = 30 + len(b"word/document.xml")
    raw[data_offset : data_offset + 8] = b"\xff\xfe\xfd\xfc\xfb\xfa\xf9\xf8"
    with pytest.raises(sources.SourceError, match=r"does not look like a \.docx"):
        sources.extract_text("corrupt.docx", bytes(raw))


def test_malformed_docx_xml_raises_source_error():
    data = _make_docx(b"<w:document><unclosed>")
    with pytest.raises(sources.SourceError, match="could not be read"):
        sources.extract_text("broken.docx", data)
