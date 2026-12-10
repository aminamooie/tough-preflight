from __future__ import annotations
from tough_preflight.blockscan import scan_blocks


def test_order_and_terminator():
    blocks, term = scan_blocks("title\nROCKS x\nELEME\nCONNE\nENDCY\n")
    assert blocks == ["ROCKS", "ELEME", "CONNE"] and term is True


def test_missing_terminator():
    blocks, term = scan_blocks("title\nROCKS\nELEME\n")
    assert term is False
