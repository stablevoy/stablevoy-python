from __future__ import annotations

from collections.abc import Callable
from http.client import HTTPException, IncompleteRead
from typing import IO
from urllib.error import HTTPError
from urllib.request import OpenerDirector, Request, build_opener

from stablevoy.errors.unexpected_response_error import UnexpectedResponseError
from stablevoy.http.deadline import Deadline
from stablevoy.http.deadline_http_handler import DeadlineHTTPHandler
from stablevoy.http.deadline_https_handler import DeadlineHTTPSHandler
from stablevoy.http.http_answer import HttpAnswer
from stablevoy.http.no_redirects import NoRedirects

# The longest page of a list is far below it.
MAX_JSON_BYTES = 16 * 1024 * 1024
# The API allows an export of 100,000 rows, so a legitimate CSV file stays below it.
MAX_FILE_BYTES = 256 * 1024 * 1024
_PIECE_BYTES = 64 * 1024


def _default_opener(deadline: Deadline) -> OpenerDirector:
    return build_opener(NoRedirects, DeadlineHTTPHandler(deadline), DeadlineHTTPSHandler(deadline))


class UrllibOpener:
    """
    The standard library's HTTP client without redirects, each exchange bounded as a whole by the timeout. Error
    statuses come back as answers; a missing, cut or broken answer is an OSError, and one over
    MAX_JSON_BYTES, or a CSV file over MAX_FILE_BYTES, an UnexpectedResponseError.
    """

    def __init__(self, opener_for: Callable[[Deadline], OpenerDirector] = _default_opener) -> None:
        self._opener_for = opener_for

    def send(self, request: Request, timeout: float) -> HttpAnswer:
        deadline = Deadline(timeout)
        try:
            answer = self._exchange(self._opener_for(deadline), request, timeout)
        except (OSError, HTTPException) as error:
            if deadline.expired:
                raise self._timed_out(timeout) from error
            if isinstance(error, HTTPException):
                raise ConnectionError(f"broken answer: {error!r}") from error
            raise
        finally:
            deadline.cancel()
        # The deadline shuts the socket down, and an answer without Content-Length just seems to end there.
        if deadline.expired:
            raise self._timed_out(timeout)
        return answer

    @staticmethod
    def _timed_out(timeout: float) -> TimeoutError:
        return TimeoutError(f"no complete answer within {timeout:g} s")

    @classmethod
    def _exchange(cls, opener: OpenerDirector, request: Request, timeout: float) -> HttpAnswer:
        max_bytes = MAX_FILE_BYTES if request.get_header("Accept") == "text/csv" else MAX_JSON_BYTES
        try:
            with opener.open(request, timeout=timeout) as response:
                return HttpAnswer(response.status, response.headers, cls._read(response, max_bytes))
        except HTTPError as error:
            with error:
                return HttpAnswer(error.code, error.headers, cls._read(error, max_bytes))

    @staticmethod
    def _read(answer: IO[bytes], max_bytes: int) -> bytes:
        body = bytearray()
        while piece := answer.read(_PIECE_BYTES):
            body += piece
            if len(body) > max_bytes:
                raise UnexpectedResponseError(f"The API answered with more than {max_bytes} bytes")
        # Reading in pieces ends without an error when the connection breaks; what Content-Length still promises tells.
        missing: int | None = getattr(answer, "length", None)
        if missing:
            raise IncompleteRead(bytes(body), missing)
        return bytes(body)
