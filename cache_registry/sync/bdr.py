import json
import requests
import sentry_sdk

from datetime import datetime


from flask import current_app

from .auth import get_auth
from .http import request_timeout


def get_absolute_url(base_url, url):
    return current_app.config[base_url] + url


def check_no_represent(undertaking):
    if (
        not undertaking.represent_id
        and undertaking.address.country.type == "NONEU_TYPE"
    ):
        return True


def do_bdr_request(url, params=None, method="get", data=None):
    """params go in the query string, data in the body (POST)."""
    auth = get_auth("BDR_ENDPOINT_USER", "BDR_ENDPOINT_PASSWORD")
    ssl_verify = current_app.config["HTTPS_VERIFY"]
    response = None
    try:
        response = getattr(requests, method)(
            url,
            params=params,
            data=data,
            auth=auth,
            verify=ssl_verify,
            timeout=request_timeout(),
        )
    except requests.ConnectionError:
        error_message = f"BDR was unreachable - {datetime.now()}"
        current_app.logger.warning(error_message)
        print(error_message)
        if sentry_sdk.get_client().is_active():
            sentry_sdk.capture_message(error_message)

    return response


def get_bdr_collections():
    endpoint = current_app.config["BDR_ENDPOINT_URL"]
    url = endpoint + "/api/collections_json"
    response = do_bdr_request(url)
    if response and response.status_code == 200:
        return response.json()


def check_bdr_request(params, relative_url):
    url = get_absolute_url("BDR_ENDPOINT_URL", relative_url)
    response = do_bdr_request(url, params)
    error_message = ""
    if (
        response is not None
        and response.headers.get("content-type") == "application/json"
    ):
        json_data = json.loads(response.content)
        if json_data.get("status") != "success":
            error_message = json_data.get("message")
        elif response.status_code != 200:
            error_message = "Invalid status code: " + response.status_code
        else:
            print(json_data.get("message"))
    else:
        error_message = "Invalid response: " + str(response)
    return not error_message


def check_if_company_folder_exists(undertaking):
    if not current_app.config.get("BDR_ENDPOINT_URL"):
        current_app.logger.warning("No bdr endpoint. No bdr call.")
        return True
    DOMAIN_TO_ZOPE_FOLDER = {"FGAS": "fgases", "ODS": "ods"}
    country_code = undertaking.country_code
    url_id = ""
    if country_code:
        country_code = country_code.lower()

        if check_no_represent(undertaking):
            country_code = "non_eu"
    if undertaking.oldcompany_account:
        url_id = undertaking.oldcompany_account
    else:
        url_id = undertaking.external_id

    relative_url = (
        f"/{DOMAIN_TO_ZOPE_FOLDER[undertaking.domain]}/{country_code}/{url_id}"
    )
    url = get_absolute_url("BDR_ENDPOINT_URL", relative_url)
    response = do_bdr_request(url, params=None, method="head")
    if response.status_code == 404:
        return False
    else:
        return True


def call_bdr(undertaking, old_collection=False):
    if not current_app.config.get("BDR_ENDPOINT_URL"):
        current_app.logger.warning("No bdr endpoint. No bdr call.")
        return True

    country_code = undertaking.country_code
    if check_no_represent(undertaking):
        country_code = "NON_EU"
    params = {
        "company_id": undertaking.external_id,
        "domain": undertaking.domain,
        "country": country_code,
        "name": undertaking.name,
    }
    if old_collection:
        params["old_collection_id"] = undertaking.oldcompany_account

    relative_url = "/ReportekEngine/update_company_collection"

    return check_bdr_request(params, relative_url)


def update_bdr_col_name(undertaking):
    """Update the BDR collection name with the new name
    For the moment, use the API script in the BDR's api/
    folder in order to change the name. This should be changed
    in the future to use a unified API for registries
    """
    DOMAIN_TO_ZOPE_FOLDER = {"FGAS": "fgases", "ODS": "ods"}
    endpoint = current_app.config["BDR_ENDPOINT_URL"]
    if not endpoint:
        current_app.logger.warning("No bdr endpoint. No bdr call.")
        return True

    country_code = undertaking.country_code

    if country_code:
        country_code = country_code.lower()

        if check_no_represent(undertaking):
            country_code = "non_eu"

        params = {
            "country_code": country_code,
            "obligation_folder_name": DOMAIN_TO_ZOPE_FOLDER.get(undertaking.domain),
            "account_uid": str(undertaking.external_id),
            "organisation_name": undertaking.name,
            "oldcompany_account": undertaking.oldcompany_account,
        }

        url = endpoint + "/api/update_organisation_name"
        # it changes data in BDR: a POST, the values in the request body
        response = do_bdr_request(url, data=params, method="post")
        error_message = ""
        if response is not None:
            try:
                res = json.loads(response.content)
            except ValueError:
                current_app.logger.warning("Could not decode response")
                res = {}
            if not res.get("updated"):
                error_message = (
                    f"Collection for id: {undertaking.external_id} not updated"
                )
            elif response.status_code != 200:
                error_message = f"Invalid status code: {response.status_code}"
        else:
            error_message = f"Invalid response: {str(response)}"
    else:
        error_message = f"Collection for id: {undertaking.external_id} not updated as company country is set to None"
    if error_message:
        current_app.logger.warning(error_message)
        print(error_message)
        if sentry_sdk.get_client().is_active():
            sentry_sdk.capture_message(error_message)
    return not error_message
