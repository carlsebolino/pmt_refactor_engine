from flask import Blueprint

bp = Blueprint("pmt", __name__, url_prefix="/pmt")

from app.pmt import routes  # noqa: E402,F401
