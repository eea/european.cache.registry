# -*- coding: utf-8 -*-

import os

# Turn this off on production
DEBUG = True if os.environ.get("DEBUG", "") in ("True", "true") else False

ODS = "ODS"
FGAS = "FGAS"

SENTRY_DSN = os.environ.get("SENTRY_DSN", "")

# SQLAlchemy 2.1 maps plain "postgresql" to the psycopg 3 driver; the app uses
# psycopg2 (psycopg 3's typed parameters break integer = string comparisons).
DB_SCHEMA = os.environ.get("DB_SCHEMA", "sqlite")
if DB_SCHEMA == "postgresql":
    DB_SCHEMA = "postgresql+psycopg2"

SQLALCHEMY_DATABASE_URI = "{schema}://{user}:{pwd}@{host}/{dbname}".format(
    schema=DB_SCHEMA,
    user=os.environ.get("DB_USER", ""),
    pwd=os.environ.get("DB_PASS", ""),
    host=os.environ.get("DB_HOST", ""),
    dbname=os.environ.get("DB_NAME", ""),
)
SQLALCHEMY_TRACK_MODIFICATIONS = False

BASE_URL = os.environ.get("BASE_URL", "http://localhost")
BASE_URL_FGAS = os.environ.get("BASE_URL_FGAS", "http://localhost")
BASE_URL_ODS = os.environ.get("BASE_URL_ODS", "http://localhost")

API_URL = BASE_URL + "/rest/api"
API_URL_FGAS = BASE_URL_FGAS + "/rest/api"
API_URL_ODS = BASE_URL_ODS + "/rest/api"
API_USER = os.environ.get("API_USER", "")
API_PASSWORD = os.environ.get("API_PASSWORD", "")
# One token, or several comma-separated ones while rotating.
API_TOKEN = os.environ.get("API_TOKEN", "")

# Read timeout (seconds) for requests to upstream services.
HTTP_TIMEOUT = int(os.environ.get("HTTP_TIMEOUT", "300"))

# Largest accepted request body (patch/stock imports); larger ones get 413.
MAX_CONTENT_LENGTH = int(os.environ.get("MAX_UPLOAD_SIZE_MB", "100")) * 1024 * 1024

BDR_HOST = os.environ.get("BDR_HOST", "")
BDR_API_URL = os.environ.get("BDR_API_URL", BDR_HOST + "/registry/api")
BDR_API_KEY = os.environ.get("BDR_API_KEY", "")

BDR_ENDPOINT_URL = os.environ.get("BDR_ENDPOINT_URL", "")
BDR_ENDPOINT_USER = os.environ.get("BDR_ENDPOINT_USER", "")
BDR_ENDPOINT_PASSWORD = os.environ.get("BDR_ENDPOINT_PASSWORD", "")

BDR_HELP_DESK_MAIL = os.environ.get("BDR_HELP_DESK_MAIL", "")


STOCKS_API_TOKEN = os.environ.get("STOCKS_API_TOKEN", "")
STOCKS_API_URL = os.environ.get("STOCKS_API_URL", "")
STOCKS_INCLUDE_TESTDATA = os.environ.get("STOCKS_INCLUDE_TESTDATA", "No")
# Extra hosts (comma separated) the stocks download link may point to, besides
# the STOCKS_API_URL host.
STOCKS_DOWNLOAD_HOSTS = os.environ.get("STOCKS_DOWNLOAD_HOSTS", "")

# Empty = log to stderr (recommended in containers)
LOG_FILE = os.environ.get("LOG_FILE", "")

# email server
MAIL_SERVER = os.environ.get("MAIL_SERVER", "")
MAIL_PORT = os.environ.get("MAIL_PORT", "")
MAIL_USE_TLS = True if os.environ.get("MAIL_USE_TLS", "") in ("True", "true") else False
MAIL_USE_SSL = True if os.environ.get("MAIL_USE_SSL", "") in ("True", "true") else False
MAIL_USERNAME = os.environ.get("MAIL_USERNAME", "")
MAIL_PASSWORD = os.environ.get("MAIL_PASSWORD", "")
MAILS_SENDER_NAME = os.environ.get("MAILS_SENDER_NAME", "Help Desk")

# TLS certificate verification for outgoing requests: on unless explicitly
# disabled with HTTPS_VERIFY=False. For internal CAs, set REQUESTS_CA_BUNDLE
# (read from the environment by requests) instead of disabling it.
HTTPS_VERIFY = os.environ.get("HTTPS_VERIFY", "") not in ("False", "false", "0")
REQUESTS_CA_BUNDLE = os.environ.get("REQUESTS_CA_BUNDLE", "")

# this switch tells if companies with no matching candidates are automatically
# verified as being so by the system or not
AUTO_VERIFY_NEW_COMPANIES = os.environ.get("AUTO_VERIFY_NEW_COMPANIES", "").split(",")

# this list of domains skips matching for all companies with the given domains
# by automatically verifying them
AUTO_VERIFY_ALL_COMPANIES = os.environ.get("AUTO_VERIFY_ALL_COMPANIES", "").split(",")

# Retrieve organisations with the following domains
MANUAL_VERIFY_ALL_COMPANIES = os.environ.get(
    "MANUAL_VERIFY_ALL_COMPANIES", "ODS,FGAS"
).split(",")

# specify if notifications mails are sent
SEND_MATCHING_MAILS = (
    True if os.environ.get("SEND_MATCHING_MAILS", "") in ("True", "true") else False
)

"""
fuzzy matching algorithm percent value
(how much should old and new be alike). ex: 75
"""
FUZZ_LIMIT = int(os.environ.get("FUZZ_LIMIT", "75"))

NOT_OBLIGED_TO_REPORT = [
    "import.of.products.or.equipment.for.laboratory.or.analytical.use",
    "import.of.products.or.equipment.containing.halon.for.critical.use.on.aircrafts",
    "export.of.products.or.equipment.containing.halon.for.critical.use.on.aircrafts",
    "import.of.products.or.equipment.for.destruction",
    "import.of.products.or.equipment.containing.halon.for.critical.uses.on.units.other.than.aircrafts",
    "export.of.products.or.equipment.covered.by.an.exemption.decision",
    "export.of.products.or.equipment.for.laboratory.or.analytical.use",
    "import.of.methyl.bromide.for.repackaging.and.re-export",
    "export.of.methyl.bromide.for.quarantine.and.pre-shipment.use",
    "import.of.products.or.equipment.covered.by.an.exemption.decision",
    "export.of.products.or.equipment.containing.halon.for.critical.uses.on.units.other.than.aircrafts",
    "export.of.metered.dose.inhalers",
]
# Undertaking objects with any of the above high level uses should be ignored
# during sync.

NO_HIGHLEVEL_TYPES = {
    "REPACKAGER",
    "PRODUCER",
    "ODS_DESTROYER",
    "ODS_FEEDSTOCK_USER",
    "ODS_PROCESS_AGENT_USER",
    "ODS_STOCKS_HOLDER",
    "ODS_NEW_SUBSTANCES_PRODUCER_IMP_EXP",
    "ODS_PRODUCER_IN_EU",
}
# Undertaking objects with any of the types above are allowed to have
# empty high level uses.

NOT_OBLIGED_TO_REPORT_ODS_TYPES = {
    "IMPORTER",
    "IMPORTER_ODS",
    "EXPORTER",
    "EXPORTER_ODS",
}

NOT_OBLIGED_TO_REPORT_FGAS_TYPES = {
    "EXPORTER_OF_EQUIPMENT_HFCS",
    "EXPORTER_HFCS",
}

COMPANIES_EXCEPTED_FROM_CHECKS = os.environ.get(
    "COMPANIES_EXCEPTED_FROM_CHECKS", ""
).split(",")

try:
    from instance.extra.localsettings import *
except ImportError:
    pass
