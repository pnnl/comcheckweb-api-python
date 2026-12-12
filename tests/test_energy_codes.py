"""Tests for the energy code chain ported from the COMcheck Web UI."""

import pytest

from comcheck_api.types.core_types import EnergyCodeOptions
from comcheck_api.utilities.energy_codes import (
    _DIRECT_BASE,
    code_chain,
    is_code_based_on,
)


@pytest.mark.parametrize(
    "base, code, expected",
    [
        ("CEZ_90_1_2013", "CEZ_90_1_2013", True),
        ("CEZ_90_1_2013", "CEZ_90_1_2022", True),
        ("CEZ_90_1_2013", EnergyCodeOptions.CEZ_90_1_2019, True),
        ("CEZ_90_1_2013", "CEZ_NYC2025_9012022", True),
        ("CEZ_90_1_2013", "CEZ_ONTARIO", True),
        ("CEZ_90_1_2013", "CEZ_MN", True),
        ("CEZ_90_1_2013", "CEZ_90_1_2010", False),
        ("CEZ_90_1_2013", "CEZ_PUERTO_RICO", False),
        ("CEZ_90_1_2013", "CEZ_IECC2024", False),
        ("CEZ_IECC2018", "CEZ_VT", True),
        ("CEZ_IECC2021", "CEZ_VT", False),
        ("CEZ_IECC2024", "CEZ_IECC2024_APPXCF", True),
        ("CEZ_IECC2009", "CEZ_NC", True),
        ("CEZ_90_1_2013", "CEZ_NOT_A_CODE", False),
        ("CEZ_90_1_2013", None, False),
        (None, "CEZ_90_1_2013", False),
    ],
)
def test_is_code_based_on(base, code, expected):
    assert is_code_based_on(base, code) is expected


def test_code_chain_is_newest_first():
    assert code_chain("CEZ_NYS2024_IECC2024")[:3] == (
        "CEZ_NYS2024_IECC2024",
        "CEZ_IECC2024",
        "CEZ_IECC2021",
    )
    assert code_chain("CEZ_NOT_A_CODE") == ("CEZ_NOT_A_CODE",)


def test_every_supported_code_is_in_the_table():
    for code in EnergyCodeOptions:
        if code.value != "NONE":
            assert code.value in _DIRECT_BASE
