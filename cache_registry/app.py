import logging
import sentry_sdk

import flask
from flask_migrate import Migrate

from cache_registry.api import api, api_manager
from cache_registry.api.views import ApiView
from cache_registry.manager import utils_manager
from cache_registry.match import match_manager
from cache_registry.misc import misc
from cache_registry.models import db
from cache_registry.sync import sync_manager

DEFAULT_CONFIG = {
    "API_URL": "http://example.com/rest/api",
    "API_URL_FGAS": "http://example.com/rest/api",
    "API_URL_ODS": "http://example.com/rest/api",
    "BDR_API_URL": "http://example.com/api",
    "HTTPS_VERIFY": True,
    "SEND_MATCHING_MAILS": False,
}


class HealthView(ApiView):
    """Liveness probe (token protected like every other route); no DB access."""

    def get(self):
        return {"status": "ok"}


# Keep personal data out of Sentry (registry contacts, usernames, ECAS ids
# travel in query params, form bodies and SQL parameters). Headers and stack
# variables keep Sentry's denylist, which filters tokens/passwords/sessions.
SENTRY_DATA_COLLECTION = {
    "user_info": False,
    "cookies": {"mode": "off"},
    "http_bodies": [],
    "url_query_params": {"mode": "off"},
    "database_query_data": False,
    "stack_frame_variables": {"mode": "denylist"},
}


def add_security_headers(response):
    # Responses carry registry and contact data: never store them in
    # browser or proxy caches, and don't let browsers guess content types.
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


def init_config(app):
    try:
        default_format = "%(asctime)s - %(name)s - %(levelname)s: %(message)s"
        default_datefmt = "%d-%m-%Y %H:%M"
        logging.basicConfig(
            level=logging.DEBUG, format=default_format, datefmt=default_datefmt
        )
        logging.getLogger("werkzeug").setLevel(logging.INFO)
        create_cli_commands(app)
    except Exception as e:
        if app.config["DEBUG"] or not app.config.get("SENTRY_DSN"):
            raise
        else:
            if not (isinstance(e, SystemExit) and e.code == 0):
                sentry_sdk.capture_exception(e)


def create_app(config={}):
    app = flask.Flask(__name__, instance_relative_config=True)
    app.config.update(DEFAULT_CONFIG)
    if not config:
        app.config.from_pyfile("settings.py", silent=True)
    else:
        app.config.update(config)
    init_config(app)
    migrate = Migrate()
    db.init_app(app)
    migrate.init_app(app, db)
    app.register_blueprint(api)
    app.register_blueprint(misc)
    create_logger(app)
    if app.config.get("SENTRY_DSN"):
        import sentry_sdk

        sentry_sdk.init(
            dsn=app.config.get("SENTRY_DSN"),
            data_collection=SENTRY_DATA_COLLECTION,
        )

    app.add_url_rule("/healthz", view_func=HealthView.as_view("healthz"))
    app.after_request(add_security_headers)

    return app


def create_logger(app):
    """Log WARNING+ to LOG_FILE when set; otherwise rely on the root stderr
    handler from init_config, so containers can run with a read-only FS."""
    log_file = app.config.get("LOG_FILE")
    if not log_file:
        return
    try:
        file_handler = logging.FileHandler(log_file)
    except OSError as e:
        app.logger.warning(
            "Cannot open LOG_FILE %r (%s); logging to stderr", log_file, e
        )
        return
    file_handler.setLevel(logging.WARNING)
    app.logger.addHandler(file_handler)
    file_handler.setFormatter(logging.Formatter("""
    Message [%(asctime)s]:
    %(message)s
    """))


def create_cli_commands(app):
    app.cli.add_command(api_manager)
    app.cli.add_command(match_manager)
    app.cli.add_command(sync_manager)
    app.cli.add_command(utils_manager)
