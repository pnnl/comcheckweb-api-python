"""Offline answers for ``COMcheckClient.is_code_based_on``.

Holds the (base code, code) pairs the tests use that COMcheck Web (dev site)
answers ``true`` for; every other pair is ``false``.
"""

from typing import Optional

import httpx

IS_CODE_BASED_ON = "/is-code-based-on"

BASED_ON = {
    "CEZ_90_1_2013": {
        "CEZ_90_1_2013",
        "CEZ_90_1_2016",
        "CEZ_90_1_2019",
        "CEZ_90_1_2022",
        "CEZ_NYC2025_9012022",
        "CEZ_NYSTRETCH_90_1_2016",
        "CEZ_MN",
        "CEZ_ONTARIO",
        "CEZ_DC2017",
    },
    "CEZ_IECC2009": {
        "CEZ_IECC2018",
        "CEZ_IECC2021",
        "CEZ_IECC2024",
        "CEZ_IECC2024_APPXCF",
        "CEZ_NYC2025_IECC2024",
        "CEZ_VT",
        "CEZ_VT2024_IECC2021",
        "CEZ_FL",
        "CEZ_MAS",
        "CEZ_NC",
        "CEZ_CO_DENVER_IECC2021",
    },
}


def based_on(base_code: str, code: str) -> bool:
    return code in BASED_ON.get(base_code, set())


def code_lineage_response(request: httpx.Request) -> Optional[httpx.Response]:
    """Answer a code lineage request, or return ``None`` for other requests."""
    if not request.url.path.endswith(IS_CODE_BASED_ON):
        return None
    code = request.url.path.rsplit("/", 2)[-2]
    return httpx.Response(
        200,
        json={"message": "", "data": based_on(request.url.params["baseCode"], code)},
    )
