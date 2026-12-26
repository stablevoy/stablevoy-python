from __future__ import annotations

from typing import NoReturn, Self, SupportsIndex


class KeepsSecret:
    """
    An object that holds an API key or a webhook secret. It cannot be pickled, since the secret would end up in the cache
    or the queue the pickle goes to. A copy is the object itself: nothing in it changes after it is built.
    """

    def __reduce_ex__(self, protocol: SupportsIndex, /) -> NoReturn:
        raise TypeError(f"{type(self).__name__} holds a secret and cannot be pickled; build it again from the secret where it is needed")

    def __copy__(self) -> Self:
        return self

    def __deepcopy__(self, memo: dict[int, object]) -> Self:
        return self
