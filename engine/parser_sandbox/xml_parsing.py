"""A hardened XML parser for a future admitted format; unreachable until XML is admitted.

``hardened_xml`` parses with expat and refuses, at the first occurrence, any DOCTYPE (so no DTD,
internal subset or entity declaration can exist), any ENTITY, unparsed entity or notation
declaration, any external entity reference, and parameter-entity parsing is set to never. It
also bounds the body, the element depth and the element count. It returns a small immutable
tree; it never resolves a URL, a file or a system identifier.

``admit_format`` admits no XML today (``SUPPORTED_FORMATS`` is strict JSON only), so no plan can
route content here; the function is tested now so the future activation path stays proved.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final, NoReturn
from xml.parsers import expat

from .refusals import XmlRefused

MAX_XML_DEPTH: Final = 32
MAX_XML_ELEMENTS: Final = 100_000


@dataclass(frozen=True, slots=True)
class XmlElement:
    """One element: its tag, attributes in document order, text and children."""

    tag: str
    attributes: tuple[tuple[str, str], ...]
    text: str
    children: tuple[XmlElement, ...]


def hardened_xml(data: bytes, *, max_bytes: int) -> XmlElement:
    """The root element of ``data`` (module docstring). ``max_bytes`` bounds the body."""
    if type(data) is not bytes:
        raise XmlRefused("not_bytes", "XML parses original bytes")
    if type(max_bytes) is not int or max_bytes <= 0 or len(data) > max_bytes:
        raise XmlRefused("body_too_large", f"{len(data)} bytes; bound {max_bytes}")
    parser = expat.ParserCreate()
    parser.SetParamEntityParsing(expat.XML_PARAM_ENTITY_PARSING_NEVER)
    stack: list[tuple[str, tuple[tuple[str, str], ...], list[str], list[XmlElement]]] = []
    roots: list[XmlElement] = []
    count = 0

    def refuse(code: str) -> NoReturn:
        raise XmlRefused(code, f"line {parser.CurrentLineNumber}")

    def start(tag: str, attributes: dict[str, str]) -> None:
        nonlocal count
        count += 1
        if count > MAX_XML_ELEMENTS:
            refuse("too_many_elements")
        if len(stack) >= MAX_XML_DEPTH:
            refuse("depth_exceeded")
        stack.append((tag, tuple(attributes.items()), [], []))

    def end(_tag: str) -> None:
        tag, attributes, text, children = stack.pop()
        element = XmlElement(tag, attributes, "".join(text), tuple(children))
        (stack[-1][3] if stack else roots).append(element)

    def characters(text: str) -> None:
        if stack:
            stack[-1][2].append(text)

    def doctype(*_args: object) -> None:
        refuse("doctype_refused")

    def entity(*_args: object) -> None:
        refuse("entity_refused")

    def external(*_args: object) -> int:
        refuse("external_reference_refused")

    def default(text: str) -> None:
        if text.startswith("&"):
            refuse("entity_refused")

    parser.StartElementHandler = start
    parser.EndElementHandler = end
    parser.CharacterDataHandler = characters
    parser.StartDoctypeDeclHandler = doctype
    parser.EntityDeclHandler = entity
    parser.UnparsedEntityDeclHandler = entity
    parser.NotationDeclHandler = entity
    parser.ExternalEntityRefHandler = external
    parser.SkippedEntityHandler = entity
    parser.DefaultHandler = default
    try:
        parser.Parse(data, True)
    except expat.ExpatError as exc:
        raise XmlRefused("malformed_xml", str(exc)) from exc
    except (LookupError, ValueError) as exc:  # a declared encoding expat cannot decode
        raise XmlRefused("unsupported_encoding", type(exc).__name__) from exc
    if len(roots) != 1:
        raise XmlRefused("malformed_xml", "exactly one root element")
    return roots[0]


__all__ = ["MAX_XML_DEPTH", "MAX_XML_ELEMENTS", "XmlElement", "hardened_xml"]
