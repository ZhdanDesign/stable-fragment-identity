"""Canonical serialization rules (master prompt §13).

Determinism is the whole point of the exact layer, so the rules that turn a
node into bytes are written down here once and nowhere else.

Rules
-----
1. Encoding is always UTF-8, without BOM.
2. Unicode is normalized to NFC before hashing.
3. Line endings are normalized to ``\\n``; a trailing newline is stripped.
4. Horizontal whitespace runs collapse to a single space, and every line is
   stripped — a document reflowed by an editor keeps its coordinate.
5. Fields are serialized in a fixed order with an explicit length prefix, so
   no concatenation of two different field sets can collide.
6. Children are serialized in their structural order (see §10 for the
   canonical ordering of unordered collections).
7. Storage metadata (mtime, absolute path, indexing timestamp) never enters
   the canonical form. Only ``content identity`` does.

The version constant is part of every domain separator: changing any rule
above requires bumping it, which invalidates old coordinates on purpose.
"""

from __future__ import annotations

import re
import unicodedata

COORDINATE_VERSION = "cs1"

_HORIZONTAL_WS = re.compile(r"[ \t  -   　]+")
_BLANK_RUN = re.compile(r"\n{3,}")


def canonical_text(text: str) -> str:
    """Normalize free text to its canonical form."""
    text = unicodedata.normalize("NFC", text)
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = _HORIZONTAL_WS.sub(" ", text)
    text = "\n".join(line.strip() for line in text.split("\n"))
    text = _BLANK_RUN.sub("\n\n", text)
    return text.strip("\n")


def canonical_bytes(text: str) -> bytes:
    """Canonical UTF-8 bytes of free text."""
    return canonical_text(text).encode("utf-8")


def domain(*parts: str) -> bytes:
    """Build a versioned domain separator.

    ``domain("leaf", "paragraph")`` -> ``b"cs1:leaf:paragraph:"``. Distinct
    domains keep leaf hashes, parent hashes and gear states in separate hash
    universes even when the underlying bytes coincide.
    """
    return (":".join((COORDINATE_VERSION, *parts)) + ":").encode("utf-8")


def framed(*chunks: bytes) -> bytes:
    """Length-prefixed concatenation — an injective encoding of a field list.

    Without framing, ``("ab", "c")`` and ``("a", "bc")`` would serialize
    identically and two structurally different nodes could share a coordinate.
    """
    out = bytearray()
    for chunk in chunks:
        out += len(chunk).to_bytes(8, "big")
        out += chunk
    return bytes(out)


def canonical_child_order[T](children: list[T], key) -> list[T]:
    """Canonical ordering for collections whose order is not part of identity.

    Ordered collections (sections inside a document, paragraphs inside a
    section) keep their structural order. Unordered ones — the entries of a
    directory, whose order is whatever ``readdir`` happened to return — are
    sorted by a stable key so two machines agree. Filesystem entries sort by
    their relative path, which is both deterministic and readable.
    """
    return sorted(children, key=key)
