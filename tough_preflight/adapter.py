from __future__ import annotations
from pathlib import Path
from .model import Deck, Element, Connection, Generator, InitialCondition
from .blockscan import scan_blocks

try:
    from toughio._exceptions import ReadError as _ToughioReadError
except ImportError:  # pragma: no cover — guards against toughio moving this private module
    _ToughioReadError = None  # type: ignore[assignment,misc]

_READ_ERRORS = (OSError, ValueError) + ((_ToughioReadError,) if _ToughioReadError else ())


class LoadError(Exception):
    """A deck or MESH file could not be read. The message names the file and the reason."""


def deck_from_toughio(parsed: dict, block_order: list[str], has_terminator: bool,
                      eos: str | None = None, title_record: str | None = None) -> Deck:
    elements_d: dict = parsed.get("elements", {}) or {}
    conns_d: dict = parsed.get("connections", {}) or {}
    # label_len is derived from the first element and assumes uniform width within a deck
    # (safe per-deck; a mixed-width inline+MESH merge could mis-split — known v1 limitation).
    label_len = len(next(iter(elements_d))) if elements_d else 5
    elements = [Element(name=lbl, rock=(props or {}).get("material"))
                for lbl, props in elements_d.items()]
    connections = [Connection(element_1=key[:label_len], element_2=key[label_len:])
                   for key in conns_d]
    generators = [Generator(element=g["label"], name=g.get("name", ""))
                  for g in parsed.get("generators", []) or []]
    incon = [InitialCondition(element=lbl, n_values=len((props or {}).get("values", [])))
             for lbl, props in (parsed.get("initial_conditions", {}) or {}).items()]
    return Deck(
        title_record=title_record,
        block_order=list(block_order), has_terminator=has_terminator,
        eos=eos.upper() if isinstance(eos, str) else None,
        # toughio reads MULTI's NK and NKIN into these keys; they are absent without MULTI.
        multi_nk=parsed.get("n_component") or None,
        multi_nkin=parsed.get("n_component_incon") or None,
        rocks=list((parsed.get("rocks", {}) or {}).keys()),
        elements=elements, connections=connections,
        generators=generators, initial_conditions=incon,
        uses_external_mesh=("ELEME" not in block_order),
    )


def _read(path: str | Path, what: str) -> tuple[str, dict]:
    """Return the text of one file and toughio's reading of it, or raise LoadError.

    `what` is "deck" or "MESH file"; the message names the file as the caller gave it.
    """
    import toughio

    def fail(reason: str) -> LoadError:
        return LoadError(f"could not load {what} '{path}': {reason}")

    try:
        text = Path(path).read_text()
        if not text.strip():
            raise fail("the file has only blank lines" if text else "the file is empty")
        if scan_blocks(text) == ([], False):
            raise fail("no line starts with a block keyword such as ROCKS, ELEME or ENDCY")
        return text, dict(toughio.read_input(str(path)))
    except _READ_ERRORS as e:
        # Some of toughio's errors carry no message; the error's type is then the reason.
        raise fail(str(e).strip() or f"{type(e).__name__}, with no message") from e


def load_deck(path: str | Path, eos: str | None = None,
              mesh_path: str | Path | None = None) -> Deck:
    """Read a deck, and a MESH file if one is given. Raises LoadError naming the file."""
    text, parsed = _read(path, "deck")
    block_order, has_terminator = scan_blocks(text)
    if mesh_path:                       # merge external MESH grid for cross-ref
        _, mesh = _read(mesh_path, "MESH file")
        parsed.setdefault("elements", {}).update(mesh.get("elements", {}) or {})
        parsed.setdefault("connections", {}).update(mesh.get("connections", {}) or {})
    return deck_from_toughio(parsed, block_order, has_terminator, eos=eos,
                             title_record=text.splitlines()[0])
