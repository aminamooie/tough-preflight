"""Code names and NSEQ sequences (TOUGH2 guide, pp. 168 and 171-174)."""

from __future__ import annotations
import pytest
from tough_preflight.names import code_number, expand, name_key, step


@pytest.mark.parametrize(
    ("name", "number"),
    [
        ("A11 1", 1),
        ("A1101", 1),
        ("A1110", 10),
        ("A11 0", 0),
        ("A11  ", 0),
        ("A1199", 99),
        ("A11-1", -1),
        ("A11AB", None),
        ("AAA011", None),
        ("A1", None),
        ("A11²1", None),
        ("A11 ٢", None),  # digits that are not 0-9
    ],
)
def test_code_number_reads_the_i2_field(name, number):
    assert code_number(name) == number


def test_names_compare_by_el_and_ne():
    assert name_key("A1101") == name_key("A11 1") != name_key("B11 1")
    assert name_key("A11AB") == "A11AB"


def test_step_writes_the_number_as_i2():
    assert step("A11 1", 1) == "A11 2"
    assert step("A11 9", 1) == "A1110"
    assert step("A1101", 1) == "A11 2"
    assert step("A1199", 1) is None
    assert step("A11 0", -1) is None
    assert step("A11AB", 1) is None


def test_expand_follows_nseq_and_nadd():
    assert expand("A11 1", 2, 1) == (["A11 1", "A11 2", "A11 3"], None)
    assert expand("A11 1", 2, 10) == (["A11 1", "A1111", "A1121"], None)
    assert expand("A11 9", 2, -3) == (["A11 9", "A11 6", "A11 3"], None)


def test_blank_or_negative_nseq_is_one_name():
    for nseq in (None, 0, -2):
        assert expand("A11 1", nseq, 1) == (["A11 1"], None)


def test_blank_nadd_repeats_the_name():
    assert expand("A11 1", 1, None) == (["A11 1", "A11 1"], None)


def test_names_stop_at_the_edge_of_two_digits():
    assert expand("A1198", 3, 1) == (["A1198", "A1199"], "past 99")
    assert expand("A11 1", 2, -1) == (["A11 1", "A11 0"], "below 0")


def test_a_name_without_a_code_number_is_not_expanded():
    assert expand("A11AB", 2, 1) == (["A11AB"], "no code number")
    assert expand("AAA0001", 1, 1) == (["AAA0001"], "no code number")
