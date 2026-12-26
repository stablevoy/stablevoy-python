from __future__ import annotations

from io import BufferedReader


class HeaderReader(BufferedReader):
    """Reads an answer and remembers its last line, so that it is known whether the headers ended or the connection did."""

    last_line = b""

    def readline(self, size: int | None = -1, /) -> bytes:
        self.last_line = super().readline(-1 if size is None else size)
        return self.last_line
