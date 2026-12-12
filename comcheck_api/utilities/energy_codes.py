"""Which energy code each COMcheck code is based on.

A port of ``isCodeBasedOn`` and its ``baseCodes`` table in the COMcheck Web UI
(``packages/domain-types/src/energy-code.ts`` in comcheckweb-monorepo). Keep
the two in step when codes are added.
"""

from typing import Any, Dict, Optional, Tuple

# Each code maps to the code it's directly based on.
_DIRECT_BASE: Dict[str, Optional[str]] = {
    "CEZ_90_1_1999": None,
    "CEZ_90_1_2001": "CEZ_90_1_1999",
    "CEZ_90_1_2004": "CEZ_90_1_2001",
    "CEZ_90_1_2007": "CEZ_90_1_2004",
    "CEZ_90_1_2010": "CEZ_90_1_2007",
    "CEZ_90_1_2013": "CEZ_90_1_2010",
    "CEZ_90_1_2016": "CEZ_90_1_2013",
    "CEZ_90_1_2019": "CEZ_90_1_2016",
    "CEZ_90_1_2022": "CEZ_90_1_2019",
    "CEZ_ONTARIO": "CEZ_90_1_2013",
    "CEZ_DC2017": "CEZ_90_1_2013",
    "CEZ_PUERTO_RICO": "CEZ_90_1_2007",
    "CEZ_NYSTRETCH_90_1_2016": "CEZ_90_1_2016",
    "CEZ_NYSTRETCH_NYC_90_1_2016": "CEZ_90_1_2016",
    "CEZ_NYSTRETCH_90_1_11_G": "CEZ_90_1_2016",
    "CEZ_NYSTRETCH_NYC_90_1_11_G": "CEZ_90_1_2016",
    "CEZ_CO_DENVER_90_1_2016": "CEZ_90_1_2016",
    "CEZ_MN": "CEZ_90_1_2019",
    "CEZ_NYS2025_9012022": "CEZ_90_1_2022",
    "CEZ_NYC2025_9012022": "CEZ_90_1_2022",
    "CEZ_IECC2001": None,
    "CEZ_IECC2003": "CEZ_IECC2001",
    "CEZ_IECC2004": "CEZ_IECC2003",
    "CEZ_IECC2006": "CEZ_IECC2004",
    "CEZ_IECC2009": "CEZ_IECC2006",
    "CEZ_IECC2012": "CEZ_IECC2009",
    "CEZ_IECC2015": "CEZ_IECC2012",
    "CEZ_IECC2018": "CEZ_IECC2015",
    "CEZ_IECC2021": "CEZ_IECC2018",
    "CEZ_IECC2024": "CEZ_IECC2021",
    "CEZ_IECC2024_APPXCF": "CEZ_IECC2024",
    "CEZ_CHICAGO_IECC2022": "CEZ_IECC2021",
    "CEZ_OR": "CEZ_IECC2009",
    "CEZ_NC": "CEZ_IECC2009",
    "CEZ_FL": "CEZ_IECC2018",
    "CEZ_VT": "CEZ_IECC2018",
    "CEZ_NY": "CEZ_IECC2018",
    "CEZ_NEWYORKCITY": "CEZ_IECC2015",
    "CEZ_NYSTRETCH_NYC_IECC2018": "CEZ_IECC2018",
    "CEZ_NYSTRETCH_IECC2018": "CEZ_IECC2018",
    "CEZ_CO_BOULDER": "CEZ_IECC2018",
    "CEZ_CO_DENVER": "CEZ_IECC2018",
    "CEZ_MAS": "CEZ_IECC2018",
    "CEZ_MAS_STRETCH_IECC2021": "CEZ_IECC2021",
    "CEZ_CO_DENVER_IECC2021": "CEZ_IECC2021",
    "CEZ_VT2024_IECC2021": "CEZ_IECC2021",
    "CEZ_LA2021_IECC2021": "CEZ_IECC2021",
    "CEZ_NYS2024_IECC2024": "CEZ_IECC2024",
    "CEZ_NYC2025_IECC2024": "CEZ_IECC2024",
    "CEZ_TUCSON_IECC2024": "CEZ_IECC2024",
}


def _code_name(code: Any) -> str:
    return str(getattr(code, "value", code) or "")


def code_chain(code: Any) -> Tuple[str, ...]:
    """Return ``code`` followed by every code it's based on, newest first.

    A code that isn't in the table returns just itself.
    """
    chain = []
    current: Optional[str] = _code_name(code)
    while current and current not in chain:
        chain.append(current)
        current = _DIRECT_BASE.get(current)
    return tuple(chain)


def is_code_based_on(base_code: Any, code: Any) -> bool:
    """Return whether ``code`` is ``base_code`` or is based on it.

    For example, ``is_code_based_on("CEZ_90_1_2013", "CEZ_NYC2025_9012022")``
    is True, and so is ``is_code_based_on("CEZ_IECC2018", "CEZ_VT")``.
    """
    base = _code_name(base_code)
    return bool(base) and base in code_chain(code)
