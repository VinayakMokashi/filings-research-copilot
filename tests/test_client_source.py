"""A cited page from the API: a page it doesn't have is None, and any other failure raises,
so a caller that keeps pages never keeps an outage as a page that isn't there."""

from __future__ import annotations

from collections.abc import Callable

import httpx
import pytest

from copilot.api.client import CopilotClient, GoogleIdToken, PageUnavailableError

PAGE = {
    "doc_name": "ACME_2022_10K",
    "page": 26,
    "label": "Acme Corp, Form 10-K for fiscal 2022, PDF page 27",
    "section": "Item 7",
    "text": "Net sales rose 4 percent.",
}
Handler = Callable[[httpx.Request], httpx.Response]


def client(handler: Handler, auth: httpx.Auth | None = None) -> CopilotClient:
    return CopilotClient(
        "http://api", "ui-pages", transport=httpx.MockTransport(handler), auth=auth
    )


def test_a_page_comes_back_and_one_the_api_lacks_is_none() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/v1/sources/ACME_2022_10K/26":
            return httpx.Response(200, json=PAGE)
        return httpx.Response(404, json={"detail": "No such page."})

    api = client(handler)

    assert api.source("ACME_2022_10K", 26) == PAGE
    assert api.source("ACME_2022_10K", 999) is None


@pytest.mark.parametrize("status", [403, 429, 500, 503])
def test_a_refusal_or_an_outage_raises(status: int) -> None:
    api = client(lambda request: httpx.Response(status, text="Rate exceeded."))

    with pytest.raises(PageUnavailableError, match=f"HTTP {status}"):
        api.source("ACME_2022_10K", 26)


def test_a_timeout_a_lost_connection_and_a_failed_signature_raise() -> None:
    def timeout(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("timed out", request=request)

    def refused(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("refused", request=request)

    def no_metadata_server(audience: str) -> str:
        raise httpx.ConnectError("the metadata server can't be reached")

    unsigned = GoogleIdToken("http://api", fetch=no_metadata_server)
    cases = [
        (client(timeout), "ReadTimeout"),
        (client(refused), "ConnectError"),
        (client(lambda request: httpx.Response(200, json=PAGE), unsigned), "ConnectError"),
    ]

    for api, failure in cases:
        with pytest.raises(PageUnavailableError, match=failure):
            api.source("ACME_2022_10K", 26)


def test_a_reply_that_isnt_json_raises() -> None:
    api = client(lambda request: httpx.Response(200, text="<html>Service Unavailable</html>"))

    with pytest.raises(PageUnavailableError, match="wasn't JSON"):
        api.source("ACME_2022_10K", 26)
