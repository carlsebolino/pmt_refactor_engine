from copy import deepcopy
from io import BytesIO

from flask import (
    abort,
    current_app,
    jsonify,
    redirect,
    render_template,
    request,
    send_file,
    session,
    url_for,
)
from werkzeug.utils import secure_filename

from app.errors.responses import json_errors
from app.pmt import bp
from app.pmt.domain import (
    COMPLEXITIES,
    FIELD_LOCK_PHASES,
    FUNCTIONS_INVOLVED,
    INITIATING_FUNCTIONS,
    LIFECYCLE_NAMES,
    LIFECYCLES,
    NONE_FUNCTION,
    PMTS_INVOLVED,
    PRODUCT_LINES_INVOLVED,
    PURPOSE_HIERARCHY,
    DomainValidationError,
    MaintenanceActivity,
    PermissionDeniedError,
    TransitionError,
    validate_for_transition,
)
from app.pmt.forms import activity_from_form
from app.pmt.permissions import ROLES

FILTER_FIELDS = (
    "search",
    "lifecycle",
    "priority",
    "complexity",
    "initiating_function",
    "activity_status",
    "product_numbers",
    "purchasing_function",
    "category_manager",
    "driver",
)
MULTI_FILTER_FIELDS = (
    "search_fields",
    "functions",
    "divisions",
    "pmts",
    "product_lines",
    "purpose1",
    "purpose2",
)
SEARCH_FIELDS = ("id", "title", "description")

MAX_ATTACHMENT_BYTES = 5 * 1024 * 1024


def shared_filters():
    saved = session.get("pmt_filters", {})
    filters = {name: saved.get(name, "") for name in FILTER_FIELDS}
    for name in MULTI_FILTER_FIELDS:
        value = saved.get(name, [])
        filters[name] = (
            [value]
            if isinstance(value, str) and value
            else value
            if isinstance(value, list)
            else []
        )
    if "clear_filters" in request.args:
        filters = {**dict.fromkeys(FILTER_FIELDS, ""), **{name: [] for name in MULTI_FILTER_FIELDS}}
    elif "apply_filters" in request.args:
        filters = {name: request.args.get(name, "").strip() for name in FILTER_FIELDS}
        filters.update({name: request.args.getlist(name) for name in MULTI_FILTER_FIELDS})
    else:
        filters.update(
            {name: request.args[name].strip() for name in FILTER_FIELDS if name in request.args}
        )
        filters.update(
            {
                name: request.args.getlist(name)
                for name in MULTI_FILTER_FIELDS
                if name in request.args
            }
        )
    for name in MULTI_FILTER_FIELDS:
        filters[name] = [
            value.strip() for value in filters[name] if isinstance(value, str) and value.strip()
        ]
    filters["search_fields"] = [name for name in filters["search_fields"] if name in SEARCH_FIELDS]
    if filters["priority"] == "All":
        filters["priority"] = ""
    elif filters["priority"] == "None":
        filters["priority"] = "Backlog"
    session["pmt_filters"] = filters
    return filters


def portfolio_filter_options(filters):
    activities = pmt_service().list()
    values = {
        "functions": set(FUNCTIONS_INVOLVED),
        "divisions": {"CBS", "DBS", "IND", "WU", "Service"},
        "pmts": set(PMTS_INVOLVED),
        "product_lines": set(PRODUCT_LINES_INVOLVED),
        "purpose1": set(PURPOSE_HIERARCHY),
        "purpose2": {item for choices in PURPOSE_HIERARCHY.values() for item in choices},
    }
    purposes = {name: set(choices) for name, choices in PURPOSE_HIERARCHY.items()}
    for activity in activities:
        values["functions"].update(activity.functions_involved)
        values["divisions"].update(activity.divisions_involved)
        values["pmts"].update(activity.pmts_involved)
        values["product_lines"].update(activity.product_lines_involved)
        if activity.purpose_level_1:
            values["purpose1"].add(activity.purpose_level_1)
            if activity.purpose_level_2:
                purposes.setdefault(activity.purpose_level_1, set()).add(activity.purpose_level_2)
        if activity.purpose_level_2:
            values["purpose2"].add(activity.purpose_level_2)
    for name in values:
        values[name].update(filters[name])
    return {name: sorted(options, key=str.casefold) for name, options in values.items()}, {
        name: sorted(options, key=str.casefold) for name, options in purposes.items()
    }


def pmt_service():
    return current_app.extensions["pmt_service"]


def current_role():
    if current_app.config.get("APP_ENV") != "development":
        return "Admin"
    role = session.get("pmt_role", "User")
    return role if role in ROLES else "User"


def current_initiator():
    if current_app.config.get("ENTRA_AUTH_ENABLED"):
        from flask_login import current_user

        if current_user.is_authenticated:
            return next(
                (
                    value.strip()
                    for value in (
                        current_user.full_name,
                        current_user.preferred_username,
                        current_user.email,
                    )
                    if value and value.strip()
                ),
                "",
            )
        return ""
    return "Development user" if current_app.config.get("APP_ENV") == "development" else ""


def read_attachment():
    upload = request.files.get("businessCase")
    if not upload or not upload.filename:
        return None
    name = secure_filename(upload.filename)
    if not name or len(name) > 255:
        raise DomainValidationError({"attachments": "Choose a file with a valid name."})
    content = upload.stream.read(MAX_ATTACHMENT_BYTES + 1)
    if len(content) > MAX_ATTACHMENT_BYTES:
        raise DomainValidationError({"attachments": "Attachment must be no larger than 5 MB."})
    return {"name": name, "temporary": True}, content


@bp.app_context_processor
def pmt_template_context():
    return {
        "pmt_role": current_role(),
        "pmt_roles": ROLES,
        "purpose_hierarchy": PURPOSE_HIERARCHY,
        "filter_function_options": INITIATING_FUNCTIONS,
        "none_function_value": NONE_FUNCTION,
    }


def pmt_role_context():
    return {"pmt_role": current_role(), "pmt_roles": ROLES, "purpose_hierarchy": PURPOSE_HIERARCHY}


@bp.post("/role")
def set_role():
    if current_app.config.get("APP_ENV") != "development":
        abort(403, description="Development role switching is unavailable outside Development.")
    role = request.form.get("role", "User")
    if role not in ROLES:
        abort(400, description="Invalid Development role.")
    session["pmt_role"] = role
    return redirect(request.referrer or url_for("pmt.landing"))


@bp.get("/")
def landing():
    return render_template("pmt/landing.html")


@bp.route("/activities/create", methods=["GET", "POST"])
def create_activity():
    initiator_name = current_initiator()
    if request.method == "POST":
        request.max_content_length = MAX_ATTACHMENT_BYTES + 1024 * 1024
        activity = activity_from_form(request.form)
        activity.activity_initiator = initiator_name
        activity.activity_driver = initiator_name
        try:
            if not initiator_name:
                raise DomainValidationError(
                    {"activity_initiator": "Sign in to create an activity."}
                )
            upload = read_attachment()
            if upload:
                activity.attachments = [upload[0]]
            created = pmt_service().create(activity, current_role())
            if upload:
                pmt_service().store_attachment(created.id, upload[1])
            session["pmt_created_id"] = created.id
            return redirect(url_for("pmt.portfolio", created="1"))
        except DomainValidationError as exc:
            activity.attachments = []
            return render_template(
                "pmt/activity_form.html",
                activity=activity,
                errors=exc.errors,
                mode="create",
                initiator_name=initiator_name,
                complexes=COMPLEXITIES,
                functions=INITIATING_FUNCTIONS,
                involved_functions=FUNCTIONS_INVOLVED,
                involved_pmts=PMTS_INVOLVED,
                involved_product_lines=PRODUCT_LINES_INVOLVED,
            ), 422
    return render_template(
        "pmt/activity_form.html",
        activity=None,
        errors={},
        mode="create",
        initiator_name=initiator_name,
        complexes=COMPLEXITIES,
        functions=INITIATING_FUNCTIONS,
        involved_functions=FUNCTIONS_INVOLVED,
        involved_pmts=PMTS_INVOLVED,
        involved_product_lines=PRODUCT_LINES_INVOLVED,
    )


@bp.get("/portfolio")
def portfolio():
    filters = shared_filters()
    activities = pmt_service().list(**filters)
    filter_options, filter_purposes = portfolio_filter_options(filters)
    created_id = session.pop("pmt_created_id", None)
    deleted_id = session.pop("pmt_deleted_id", None)
    return render_template(
        "pmt/portfolio.html",
        activities=activities,
        created_activity=pmt_service().get(created_id) if created_id else None,
        deleted_activity_id=deleted_id,
        filters=filters,
        filter_options=filter_options,
        filter_purposes=filter_purposes,
        view=request.args.get("view", "table"),
        aggregations=pmt_service().aggregations(**filters),
        lifecycle_options=("IL1.1", "IL1.2", "IL1.3", "IL2", "IL3", "IL4", "IL5"),
        priority_options=("Backlog", "Prioritized", "Rejected"),
        function_options=INITIATING_FUNCTIONS,
        status_options=("Not started", "On track", "Challenged", "Decision required"),
    )


@bp.get("/activities/<activity_id>")
def activity_detail(activity_id):
    activity = pmt_service().get(activity_id)
    if activity is None:
        abort(404, description="The Maintenance Activity was not found.")
    if request.args.get("overlay") == "1":
        return render_template(
            "pmt/_activity_overlay.html",
            activity=activity,
            stages=LIFECYCLES,
            attachment_available=pmt_service().get_attachment(activity_id) is not None,
        )
    return render_template(
        "pmt/activity_detail.html",
        activity=activity,
        attachment_available=pmt_service().get_attachment(activity_id) is not None,
    )


@bp.get("/activities/<activity_id>/attachment")
def download_attachment(activity_id):
    if current_app.config.get("ENTRA_AUTH_ENABLED"):
        from flask_login import current_user

        if not current_user.is_authenticated:
            abort(401, description="Sign in to download attachments.")
    activity = pmt_service().get(activity_id)
    content = pmt_service().get_attachment(activity_id)
    if activity is None or content is None or not activity.attachments:
        abort(404, description="The attachment is not available.")
    response = send_file(
        BytesIO(content),
        mimetype="application/octet-stream",
        as_attachment=True,
        download_name=activity.attachments[0]["name"],
    )
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Cache-Control"] = "no-store"
    return response


@bp.route("/activities/<activity_id>/edit", methods=["GET", "POST"])
def edit_activity(activity_id):
    if current_role() == "User":
        abort(403, description="The User role cannot edit existing Maintenance Activities.")
    activity = pmt_service().get(activity_id)
    if activity is None:
        abort(404, description="The Maintenance Activity was not found.")
    if request.method == "POST":
        request.max_content_length = MAX_ATTACHMENT_BYTES + 1024 * 1024
        previous_attachments = activity.attachments.copy()
        initiator = activity.activity_initiator
        updated = activity_from_form(request.form, existing=activity)
        updated.activity_initiator = initiator
        try:
            upload = read_attachment()
            if upload:
                updated.attachments = [upload[0]]
            pmt_service().update(
                updated, current_role(), int(request.form.get("version", activity.version))
            )
            if upload:
                pmt_service().store_attachment(activity_id, upload[1])
            return redirect(url_for("pmt.activity_detail", activity_id=activity_id))
        except PermissionDeniedError as exc:
            abort(403, description=str(exc))
        except DomainValidationError as exc:
            updated.attachments = previous_attachments
            return render_template(
                "pmt/activity_form.html",
                activity=updated,
                errors=exc.errors,
                mode="edit",
                complexes=COMPLEXITIES,
                functions=INITIATING_FUNCTIONS,
                involved_functions=FUNCTIONS_INVOLVED,
                involved_pmts=PMTS_INVOLVED,
                involved_product_lines=PRODUCT_LINES_INVOLVED,
            ), 422
    return render_template(
        "pmt/activity_form.html",
        activity=activity,
        errors={},
        mode="edit",
        complexes=COMPLEXITIES,
        functions=INITIATING_FUNCTIONS,
        involved_functions=FUNCTIONS_INVOLVED,
        involved_pmts=PMTS_INVOLVED,
        involved_product_lines=PRODUCT_LINES_INVOLVED,
    )


@bp.get("/mature/search")
@json_errors
def mature_search():
    if current_role() == "User":
        abort(403, description="The User role cannot mature Maintenance Activities.")
    query = request.args.get("q", "").strip()
    matches = pmt_service().list(search=query, search_fields=["id"]) if query else []
    return jsonify([{"id": item.id, "title": item.title} for item in matches[:20]])


@bp.route("/mature", methods=["GET", "POST"])
def mature():
    if current_role() == "User":
        abort(403, description="The User role cannot mature Maintenance Activities.")
    if request.method == "POST":
        request.max_content_length = MAX_ATTACHMENT_BYTES + 1024 * 1024
    activity_id = request.args.get("id", "").strip()
    activity = pmt_service().get(activity_id) if activity_id else None
    if (activity_id or request.method == "POST") and activity is None:
        abort(404, description="The Maintenance Activity was not found.")
    next_stage = (
        LIFECYCLES[LIFECYCLES.index(activity.lifecycle) + 1]
        if activity and activity.lifecycle in LIFECYCLES[:-1]
        else None
    )
    errors = {}
    submitted_version = activity.version if activity else None
    allow_legacy = bool(
        activity and activity.is_legacy and current_app.config.get("APP_ENV") == "development"
    )
    if request.method == "POST":
        if activity.is_legacy and not allow_legacy:
            abort(403, description="Legacy activities are read-only.")
        action = request.form.get("action")
        if action not in {"save", "advance"}:
            abort(400, description="Choose a valid maturity action.")
        try:
            submitted_version = int(request.form.get("version", ""))
        except ValueError:
            abort(400, description="A valid activity version is required.")
        initiator = activity.activity_initiator
        previous_attachments = activity.attachments.copy()
        updated = activity_from_form(request.form, existing=activity)
        updated.activity_initiator = initiator
        try:
            upload = read_attachment()
            if upload:
                if LIFECYCLES.index(updated.lifecycle) >= LIFECYCLES.index(
                    FIELD_LOCK_PHASES["attachments"]
                ):
                    raise DomainValidationError(
                        {"attachments": "Attachment cannot be updated in this phase."}
                    )
                updated.attachments = [upload[0]]
            if action == "advance":
                pmt_service().update_and_transition(
                    updated,
                    request.form.get("target", ""),
                    current_role(),
                    submitted_version,
                    allow_legacy=allow_legacy,
                )
            else:
                pmt_service().update(
                    updated, current_role(), submitted_version, allow_legacy=allow_legacy
                )
            if upload:
                pmt_service().store_attachment(activity_id, upload[1])
            return redirect(url_for("pmt.mature", id=activity_id, saved=action))
        except PermissionDeniedError as exc:
            abort(403, description=str(exc))
        except DomainValidationError as exc:
            updated.attachments = previous_attachments
            activity = updated
            errors = exc.errors
    requirements = (
        maturity_requirements(activity, next_stage, submitted_version, allow_legacy)
        if next_stage
        else {}
    )
    return render_template(
        "pmt/mature.html",
        activity=activity,
        activity_id=activity_id,
        next_stage=next_stage,
        requirements=requirements,
        errors=errors,
        submitted_version=submitted_version,
        allow_legacy=allow_legacy,
        stages=LIFECYCLES,
        stage_names=LIFECYCLE_NAMES,
        mode="edit",
        complexes=COMPLEXITIES,
        functions=INITIATING_FUNCTIONS,
        involved_functions=FUNCTIONS_INVOLVED,
        involved_pmts=PMTS_INVOLVED,
        involved_product_lines=PRODUCT_LINES_INVOLVED,
    ), 422 if errors else 200


def maturity_requirements(activity, target, version, allow_legacy):
    errors = validate_for_transition(activity, target)
    try:
        pmt_service().prepare_transition(
            deepcopy(activity), target, current_role(), version, allow_legacy=allow_legacy
        )
    except PermissionDeniedError as exc:
        errors["permission"] = str(exc)
    except DomainValidationError as exc:
        errors.update(exc.errors)
    return errors


@bp.post("/activities/<activity_id>/maturity-check")
@json_errors
def maturity_check(activity_id):
    if current_role() == "User":
        abort(403, description="The User role cannot mature Maintenance Activities.")
    request.max_content_length = MAX_ATTACHMENT_BYTES + 1024 * 1024
    activity = pmt_service().get(activity_id)
    if activity is None:
        abort(404, description="The Maintenance Activity was not found.")
    allow_legacy = bool(activity.is_legacy and current_app.config.get("APP_ENV") == "development")
    initiator = activity.activity_initiator
    updated = activity_from_form(request.form, existing=activity)
    updated.activity_initiator = initiator
    try:
        version = int(request.form.get("version", ""))
        size = int(request.form.get("attachment_size", "0"))
    except ValueError:
        abort(400, description="A valid activity version and attachment size are required.")
    attachment_errors = {}
    if request.form.get("attachment_selected") == "1":
        if size < 0 or size > MAX_ATTACHMENT_BYTES:
            attachment_errors["attachments"] = "Attachment must be no larger than 5 MB."
        elif LIFECYCLES.index(updated.lifecycle) >= LIFECYCLES.index(
            FIELD_LOCK_PHASES["attachments"]
        ):
            attachment_errors["attachments"] = "Attachment cannot be updated in this phase."
        else:
            updated.attachments = [{"name": "pending", "temporary": True}]
    errors = maturity_requirements(updated, request.form.get("target", ""), version, allow_legacy)
    errors.update(attachment_errors)
    return jsonify({"ready": not errors, "errors": errors})


@bp.post("/activities/<activity_id>/transition")
def transition(activity_id):
    target = request.form.get("target", "")
    try:
        pmt_service().transition(activity_id, target, current_role())
        return redirect(url_for("pmt.activity_detail", activity_id=activity_id))
    except KeyError:
        abort(404, description="The Maintenance Activity was not found.")
    except PermissionDeniedError as exc:
        abort(403, description=str(exc))
    except TransitionError as exc:
        abort(
            422,
            description=next(
                iter(exc.errors.values()), "The lifecycle transition is not permitted."
            ),
        )


@bp.get("/prioritization")
def prioritization():
    if current_role() != "Admin":
        abort(403, description="The Admin role is required to access Prioritization.")
    filters = shared_filters()
    filter_options, filter_purposes = portfolio_filter_options(filters)
    activities = [
        activity for activity in pmt_service().list(**filters) if activity.lifecycle == "IL2"
    ]
    return render_template(
        "pmt/prioritization.html",
        activities=activities,
        filters=filters,
        filter_options=filter_options,
        filter_purposes=filter_purposes,
        compare_count=sum(bool(activity_id) for activity_id in session.get("pmt_compare_ids", [])),
    )


@bp.post("/activities/<activity_id>/priority")
def priority_decision(activity_id):
    decision = request.form.get("decision", "")
    try:
        pmt_service().decide_priority(
            activity_id,
            decision,
            current_role(),
            request.form.get("comment", ""),
            allow_legacy=current_app.config.get("APP_ENV") == "development",
        )
        return redirect(url_for("pmt.prioritization", activity_id=activity_id))
    except KeyError:
        abort(404, description="The Maintenance Activity was not found.")
    except PermissionDeniedError as exc:
        abort(403, description=str(exc))
    except (DomainValidationError, TransitionError) as exc:
        abort(
            422,
            description=next(
                iter(exc.errors.values()), "The prioritization decision is not permitted."
            ),
        )


@bp.post("/activities/<activity_id>/delete")
def delete_activity(activity_id):
    try:
        pmt_service().delete_rejected(activity_id, current_role())
        session["pmt_deleted_id"] = activity_id
        return redirect(url_for("pmt.portfolio"))
    except KeyError:
        abort(404, description="The Maintenance Activity was not found.")
    except PermissionDeniedError as exc:
        abort(403, description=str(exc))
    except TransitionError as exc:
        abort(
            422,
            description=next(
                iter(exc.errors.values()), "The Maintenance Activity cannot be deleted."
            ),
        )


@bp.route("/compare", methods=["GET", "POST"])
def compare():
    if current_role() != "Admin":
        abort(403, description="The Admin role is required to compare Maintenance Activities.")
    ids = (session.get("pmt_compare_ids", []) + ["", ""])[:2]
    if request.method == "POST":
        action = request.form.get("action")
        activity_id = request.form.get("activity_id", "")
        slot = request.form.get("slot", "")
        if action in ("add", "replace") and activity_id and not pmt_service().get(activity_id):
            abort(404, description="The Maintenance Activity was not found.")
        if action == "add" and activity_id:
            if activity_id not in ids:
                ids[ids.index("") if "" in ids else 1] = activity_id
        elif action == "replace" and slot in ("0", "1"):
            ids[int(slot)] = activity_id
        elif action == "remove" and slot in ("0", "1"):
            ids[int(slot)] = ""
        session["pmt_compare_ids"] = ids
    activities = [pmt_service().get(activity_id) if activity_id else None for activity_id in ids]
    return render_template(
        "pmt/compare.html",
        activities=activities,
        all_activities=pmt_service().list(),
    )


@bp.post("/api/local-activities")
@json_errors
def sync_local_activities():
    verified_initiator = current_initiator()
    if not verified_initiator:
        abort(401, description="Sign in to restore local activities.")
    payload = request.get_json(silent=True) or {}
    activities = payload.get("activities")
    if not isinstance(activities, list):
        abort(400, description="Activities must be provided as a JSON list.")

    known_fields = set(MaintenanceActivity.__dataclass_fields__)
    created = []
    for item in activities:
        if not isinstance(item, dict) or not item.get("id"):
            continue
        if (
            current_app.config.get("ENTRA_AUTH_ENABLED")
            and item.get("activity_initiator") != verified_initiator
        ):
            continue
        if pmt_service().get(str(item["id"])):
            continue
        values = {key: value for key, value in item.items() if key in known_fields}
        if isinstance(values.get("attachments"), list):
            values["attachments"] = [
                attachment
                for attachment in values["attachments"]
                if isinstance(attachment, dict) and not attachment.get("temporary")
            ]
        values["id"] = str(values["id"])
        values["is_legacy"] = False
        values.setdefault("lifecycle", "IL1.1")
        values.setdefault("prioritization_status", "Backlog")
        activity = MaintenanceActivity(**values)
        try:
            created.append(pmt_service().create(activity, current_role()))
        except DomainValidationError:
            continue
    return jsonify({"created": [activity.id for activity in created]})
