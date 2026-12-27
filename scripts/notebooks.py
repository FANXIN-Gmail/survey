"""Validate original conference notebooks before copying them to the public site."""

from io import BytesIO
from pathlib import Path
import re
import unicodedata
from urllib.parse import unquote

from pypdf import PdfReader
from pypdf.generic import IndirectObject, StreamObject


# Explicit filenames only. Annual volumes and research papers are never candidates.
_TOPICS = {
    "speculative-decoding": ("Speculative Decoding", "推测解码"),
    "interpretability": ("Interpretability", "可解释性"),
    "safety": ("Safety", "安全"),
}
_LOCAL = re.compile(r"file:|/(?:Users|home|tmp|private|Volumes|var/folders)/|"
                    r"\b[a-z]:[/\\][a-z0-9_. -]{2,}", re.I)
_BLOCKED = {"/EmbeddedFiles", "/EF", "/AF", "/FS", "/JavaScript", "/JS",
            "/AA", "/OpenAction", "/AcroForm", "/RichMediaContent"}


def _check_path(value):
    if isinstance(value, bytes):
        value = value.decode("latin-1")
    if _LOCAL.search(unquote(value.replace("\0", ""))):
        raise ValueError("local path or file URL in notebook")


def _inspect(obj, allowed):
    # Indirect references are inspected once via the cross-reference table.
    if isinstance(obj, dict):
        if (_BLOCKED.intersection(obj) or obj.get("/Type") in ("/Filespec", "/EmbeddedFile")
                or obj.get("/Subtype") == "/FileAttachment"):
            raise ValueError("attachment or active content in notebook")
        if obj.get("/S") not in (None, "/GoTo", "/URI"):
            raise ValueError("unexpected PDF action")
        if "/URI" in obj and str(obj["/URI"]) not in allowed:
            raise ValueError("link outside the approved proceedings entries")
        if isinstance(obj, StreamObject):
            _check_path(obj.get_data())
        for value in obj.values():
            _inspect(value, allowed)
    elif isinstance(obj, list):
        for value in obj:
            _inspect(value, allowed)
    elif isinstance(obj, (str, bytes)):
        _check_path(obj)


def _normalize(text):
    return "".join(c for c in unicodedata.normalize("NFKC", text) if c.isalnum())


def _verify(content, heading, rows):
    _check_path(content)
    pdf = PdfReader(BytesIO(content), strict=True)
    if pdf.is_encrypted or content.count(b"%%EOF") != 1 or not content.rstrip().endswith(b"%%EOF"):
        raise ValueError("encrypted, incremental or malformed notebook")
    entries = [r for r in rows if r["status"] in ("reviewed", "abstract")]
    allowed = {r["url"] for r in entries if r["url"].startswith("https://")}
    _inspect(pdf.trailer, allowed)
    for generation, offsets in pdf.xref.items():
        for number in offsets:
            _inspect(pdf.get_object(IndirectObject(number, generation, pdf)), allowed)
    for number in pdf.xref_objStm:
        _inspect(pdf.get_object(number), allowed)

    # Compare the complete text, including ordering, rather than just matching titles.
    pages = []
    for i, page in enumerate(pdf.pages, 1):
        text = page.extract_text().strip()
        _check_path(text)
        first, _, rest = text.partition("\n")
        if _normalize(first) == _normalize(heading):
            text = re.sub(rf"^{i}\s*/\s*{len(pdf.pages)}\s*\n", "", rest)
        elif i == 1:
            raise ValueError("wrong conference or notebook heading")
        pages.append(text)
    expected = "".join(r["title"] + ("标签" + r["tag"] if r.get("tag") else "") + r["note"]
                       for r in entries)
    if not entries or _normalize("".join(pages)) != _normalize(expected):
        raise ValueError("notebook titles, tags or notes differ from the archive")


def notebooks(root: Path, data: dict) -> dict[str, bytes]:
    """Return checked, unmodified PDF bytes keyed exactly like collect(root)."""
    result = {}
    root = root.resolve()
    for key, rows in data.items():
        year, conference, topic = key.split("/")
        if topic not in _TOPICS:
            continue
        name, label = _TOPICS[topic]
        venue = f"{conference.upper()} {year}"
        folder = root / venue / name
        path = folder / "Notes" / f"{name} Notes.pdf"
        if not path.is_file() and key == "2026/acl/speculative-decoding":
            path = folder / path.name
        if not path.is_file():
            continue
        if path.resolve() != path:
            raise ValueError(f"{key}: notebook path crosses a symbolic link")
        content = path.read_bytes()
        try:
            _verify(content, f"{venue} · {label}论文笔记", rows)
        except ValueError as exc:
            raise ValueError(f"{key}: {exc}") from exc
        result[key] = content
    return result
