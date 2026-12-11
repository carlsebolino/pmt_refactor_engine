from flask import jsonify, render_template

from app.errors.responses import json_errors
from app.main import bp


@bp.get("/")
def index() -> str:
    return render_template("pmt/landing.html")


@bp.get("/health")
@json_errors
def health():
    return jsonify(status="ok")
