from __future__ import annotations

from http.client import HTTPResponse

from stablevoy.http.header_reader import HeaderReader


class WholeHeadersResponse(HTTPResponse):
    """
    An answer whose headers arrived whole. The standard library takes a connection cut inside the headers for their end, so an
    answer without Content-Length, or without the rest of its headers, would pass for a complete one.
    """

    def begin(self) -> None:
        reader = HeaderReader(self.fp.detach())
        self.fp = reader
        super().begin()
        if reader.last_line not in (b"\r\n", b"\n"):
            raise ConnectionError("the connection broke inside the headers of the answer")
