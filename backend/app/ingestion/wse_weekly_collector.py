import httpx

from .wse_catalog import (
    _collect,
    _http_fetch,
    CatalogError
)

from ..governance.wse_weekly_authority import (
    verify_weekly_authorization
)

from ..db.wse_workflow import list_attempts


def verify_attempt(attempt_id):

    authorization = verify_weekly_authorization()

    if authorization["decision"] != "allow":
        raise PermissionError("Weekly collection denied")

    attempts = list_attempts()

    if not any(
        item["id"] == attempt_id
        and item["status"] == "started"
        for item in attempts
    ):
        raise PermissionError("No active workflow attempt")

    return authorization


def collect_weekly(attempt_id):

    verify_attempt(attempt_id)

    def verified_fetch(url):

        try:
            verify_attempt(attempt_id)

        except PermissionError:
            raise CatalogError(
                "wse_pilot_authorization_lost"
            ) from None

        return _http_fetch(client, url)

    with httpx.Client(
        headers={
            "User-Agent": (
                "RentWiseYerevan/1.0 "
                "(Educational weekly research)"
            ),
            "Accept": "text/html"
        },
        follow_redirects=False,
        timeout=httpx.Timeout(10, connect=5),
        trust_env=False,
        limits=httpx.Limits(
            max_connections=1,
            max_keepalive_connections=1
        )
    ) as client:

        result = _collect(verified_fetch)

    verify_attempt(attempt_id)

    if result["stop_reason"] is not None:
        raise CatalogError(result["stop_reason"])

    if not result["listings"]:
        raise CatalogError("No valid listings")

    return dict(
        result,
        input_kind="real_data"
    )
