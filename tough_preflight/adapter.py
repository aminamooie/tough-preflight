from __future__ import annotations
from pathlib import Path
from .model import Deck, Element, Connection, Generator, InitialCondition
from .blockscan import scan_blocks


def deck_from_toughio(parsed: dict, block_order: list[str], has_terminator: bool,
                      eos: str | None = None) -> Deck:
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
        title=parsed.get("title"),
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


def load_deck(path: str | Path, eos: str | None = None,
              mesh_path: str | Path | None = None) -> Deck:
    import toughio
    path = Path(path)
    parsed = dict(toughio.read_input(str(path)))
    block_order, has_terminator = scan_blocks(path.read_text())
    if mesh_path:                       # merge external MESH grid for cross-ref
        mesh = toughio.read_input(str(mesh_path))
        parsed.setdefault("elements", {}).update(mesh.get("elements", {}) or {})
        parsed.setdefault("connections", {}).update(mesh.get("connections", {}) or {})
    return deck_from_toughio(parsed, block_order, has_terminator, eos=eos)
