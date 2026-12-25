from __future__ import annotations

import re

_CODE = re.compile(r"[A-Z][A-Z0-9]{2,9}")


def currency_code(value: object) -> str:
    """
    The currency code of a request, checked for its shape only: an ISO 4217 code or the code of a currency the store added
    itself. Which codes a store can use is the API's to say (currencies.for_store()).
    """
    if not isinstance(value, str) or not _CODE.fullmatch(value):
        raise ValueError("currency must be 3 to 10 capital letters and digits, the first a letter, such as EUR or COINS")
    return value
