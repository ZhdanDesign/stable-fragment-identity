"""Stable fragment identity across document revisions."""

from .canonical import canonical_text
from .methods import METHODS, Anchor, Combined, ContentAddress, FullSearch, LinePosition

__all__ = [
    "METHODS",
    "Anchor",
    "Combined",
    "ContentAddress",
    "FullSearch",
    "LinePosition",
    "canonical_text",
]
