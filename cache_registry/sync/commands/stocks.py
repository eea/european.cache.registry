import click
import json
import requests
import urllib.parse

from datetime import datetime
from io import BytesIO
from scrapy.selector import Selector
from zipfile import ZipFile

from flask import current_app

from cache_registry.models import (
    db,
    Stock,
    Undertaking,
)
from cache_registry.sync import sync_manager
from cache_registry.sync.http import request_timeout

# Upper bound for the uncompressed stocks JSON, to refuse zip bombs.
MAX_STOCKS_FILE_SIZE = 200 * 1024 * 1024
MAX_REDIRECTS = 5


def _allowed_download_hosts(api_url):
    """The stocks API host, plus any hosts listed in STOCKS_DOWNLOAD_HOSTS."""
    hosts = {urllib.parse.urlparse(api_url).hostname}
    extra = current_app.config.get("STOCKS_DOWNLOAD_HOSTS", "")
    hosts.update(h.strip().lower() for h in extra.split(",") if h.strip())
    hosts.discard(None)
    return hosts


def _check_download_url(download_url, allowed_hosts):
    parsed = urllib.parse.urlparse(download_url)
    if parsed.scheme not in ("http", "https") or parsed.hostname not in allowed_hosts:
        raise ValueError(f"Refusing to download stocks from {download_url!r}.")


def download_stocks_file(api_url, href, ssl_verify):
    """Download the file linked from the stocks API response.

    The link comes from the upstream response, so the URL and every redirect
    are restricted to the expected hosts (no requests to internal services).
    """
    allowed_hosts = _allowed_download_hosts(api_url)
    download_url = urllib.parse.urljoin(api_url, href)
    for _ in range(MAX_REDIRECTS + 1):
        _check_download_url(download_url, allowed_hosts)
        response = requests.get(
            download_url,
            verify=ssl_verify,
            timeout=request_timeout(),
            allow_redirects=False,
        )
        if not response.is_redirect:
            response.raise_for_status()
            return response.content
        download_url = urllib.parse.urljoin(download_url, response.headers["Location"])
    raise ValueError("Too many redirects while downloading the stocks file.")


@sync_manager.command("stocks")
@click.option("-y", "--year", "year", help="Year to use")
def stocks(year=None):
    return call_stocks(year)


def _update_or_create_stocks(data, undertaking):
    created = False
    stock = Stock.query.filter_by(
        year=data["year"],
        type=data["type"],
        substance_name_form=data["substance_name_form"],
        undertaking=undertaking,
        code=str(undertaking.external_id),
        undertaking_id=undertaking.id,
    ).first()
    if stock:
        stock.is_virgin = data["is_virgin"]
        stock.result = data["result"]
    else:
        stock = Stock(
            year=data["year"],
            type=data["type"],
            substance_name_form=data["substance_name_form"],
            is_virgin=data["is_virgin"],
            result=data["result"],
            code=str(undertaking.external_id),
            undertaking=undertaking,
            undertaking_id=undertaking.id,
        )
        created = True
    db.session.add(stock)
    db.session.commit()
    return stock, created


def call_stocks(year=None):
    if year:
        year = int(year)
    else:
        year = datetime.now().year
    include_test_data = current_app.config.get("STOCKS_INCLUDE_TESTDATA", "No")
    params = urllib.parse.urlencode(
        {
            "opt_showresult": "false",
            "opt_servicemode": "sync",
            "Upper_limit": year,
            "Include_testdata": include_test_data,
        }
    )
    url = "?".join([current_app.config.get("STOCKS_API_URL", ""), params])
    headers = {"Authorization": current_app.config.get("STOCKS_API_TOKEN", "")}
    ssl_verify = current_app.config["HTTPS_VERIFY"]
    response = requests.get(
        url, headers=headers, verify=ssl_verify, timeout=request_timeout()
    )
    a_href = Selector(response=response).xpath("//a/@href").get()
    if not a_href:
        raise ValueError("No download link found in the stocks API response.")
    content = download_stocks_file(url, a_href, ssl_verify)

    myzip = ZipFile(BytesIO(content))
    zip_info = myzip.infolist()[0]
    if zip_info.file_size > MAX_STOCKS_FILE_SIZE:
        raise ValueError(f"Stocks file too large: {zip_info.file_size} bytes.")
    res = myzip.open(zip_info).read()
    json_data = json.loads(res)
    stocks = Stock.query.all()
    stocks_count = len(stocks)
    for stock in stocks:
        db.session.delete(stock)
    print(f"Deleted {stocks_count} stocks")
    stocks_count = 0
    for stock in json_data:
        if stock["company_id"].startswith("ods"):
            undertaking = Undertaking.query.filter_by(
                oldcompany_account=stock["company_id"], domain="ODS"
            ).first()
        else:
            undertaking = Undertaking.query.filter_by(
                external_id=stock["company_id"], domain="ODS"
            ).first()
        if undertaking:
            stock, created = _update_or_create_stocks(stock, undertaking)
            if created:
                stocks_count += 1
    print(f"Created {stocks_count} stocks")
    return True
