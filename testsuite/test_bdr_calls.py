import importlib
from unittest import mock

from testsuite import factories

# The package-level name `bdr` is a command, not this module.
bdr = importlib.import_module("cache_registry.sync.bdr")


def _response(body=b'{"updated": true}'):
    response = mock.Mock(status_code=200, content=body)
    response.headers = {"content-type": "application/json"}
    return response


def test_update_organisation_name_is_a_post(app):
    """It changes data in BDR: a POST with the values in the body, never a GET."""
    app.config["BDR_ENDPOINT_URL"] = "https://bdr.example"
    undertaking = factories.UndertakingFactory(country_code="RO")
    with mock.patch.object(
        bdr.requests, "post", return_value=_response()
    ) as post, mock.patch.object(bdr.requests, "get") as get:
        assert bdr.update_bdr_col_name(undertaking)
    get.assert_not_called()
    assert post.call_args.args[0] == "https://bdr.example/api/update_organisation_name"
    data = post.call_args.kwargs["data"]
    assert data["account_uid"] == str(undertaking.external_id)
    assert data["organisation_name"] == undertaking.name
    assert post.call_args.kwargs["params"] is None
