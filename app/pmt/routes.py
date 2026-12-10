from flask import abort, current_app, jsonify, redirect, render_template, request, session, url_for

from app.errors.responses import json_errors
from app.pmt import bp
from app.pmt.domain import (
    COMPLEXITIES,
    FUNCTIONS_INVOLVED,
    INITIATING_FUNCTIONS,
    PURPOSE_HIERARCHY,
    DomainValidationError,
    MaintenanceActivity,
    PermissionDeniedError,
    TransitionError,
)
from app.pmt.forms import activity_from_form
from app.pmt.permissions import ROLES

FILTER_FIELDS = (
    "search",
    "lifecycle",
    "priority",
    "initiating_function",
    "activity_status",
    "title",
    "id",
    "product_numbers",
    "functions",
    "divisions",
    "pmts",
    "purpose1",
    "purpose2",
    "purchasing_function",
    "category_manager",
    "driver",
)


def shared_filters():
    saved = session.get("pmt_filters", {})
    filters = {name: saved.get(name, "") for name in FILTER_FIELDS}
    if "clear_filters" in request.args:
        filters = dict.fromkeys(FILTER_FIELDS, "")
    elif "apply_filters" in request.args:
        filters = {name: request.args.get(name, "").strip() for name in FILTER_FIELDS}
    else:
        filters.update(
            {name: request.args[name].strip() for name in FILTER_FIELDS if name in request.args}
        )
    if filters["priority"] == "All":
        filters["priority"] = ""
    elif filters["priority"] == "None":
        filters["priority"] = "Backlog"
    session["pmt_filters"] = filters
    return filters


def pmt_service():
    return current_app.extensions["pmt_service"]


def current_role():
    if current_app.config.get("APP_ENV") != "development":
        return "User"
    role = session.get("pmt_role", "User")
    return role if role in ROLES else "User"


@bp.app_context_processor
def pmt_template_context():
    return {
        "pmt_role": current_role(),
        "pmt_roles": ROLES,
        "purpose_hierarchy": PURPOSE_HIERARCHY,
        "filter_function_options": INITIATING_FUNCTIONS,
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
    if request.method == "POST":
        activity = activity_from_form(request.form)
        try:
            created = pmt_service().create(activity, current_role())
            session["pmt_created_id"] = created.id
            return redirect(url_for("pmt.portfolio", created="1"))
        except DomainValidationError as exc:
            return render_template(
                "pmt/activity_form.html",
                activity=activity,
                errors=exc.errors,
                mode="create",
                complexes=COMPLEXITIES,
                functions=INITIATING_FUNCTIONS,
                involved_functions=FUNCTIONS_INVOLVED,
            ), 422
    return render_template(
        "pmt/activity_form.html",
        activity=None,
        errors={},
        mode="create",
        complexes=COMPLEXITIES,
        functions=INITIATING_FUNCTIONS,
        involved_functions=FUNCTIONS_INVOLVED,
    )


@bp.get("/portfolio")
def portfolio():
    filters = shared_filters()
    activities = pmt_service().list(**filters)
    created_id = session.pop("pmt_created_id", None)
    return render_template(
        "pmt/portfolio.html",
        activities=activities,
        created_activity=pmt_service().get(created_id) if created_id else None,
        filters=filters,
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
    return render_template("pmt/activity_detail.html", activity=activity)


@bp.route("/activities/<activity_id>/edit", methods=["GET", "POST"])
def edit_activity(activity_id):
    if current_role() == "User":
        abort(403, description="The User role cannot edit existing Maintenance Activities.")
    activity = pmt_service().get(activity_id)
    if activity is None:
        abort(404, description="The Maintenance Activity was not found.")
    if request.method == "POST":
        updated = activity_from_form(request.form, existing=activity)
        try:
            pmt_service().update(
                updated, current_role(), int(request.form.get("version", activity.version))
            )
            return redirect(url_for("pmt.activity_detail", activity_id=activity_id))
        except PermissionDeniedError as exc:
            abort(403, description=str(exc))
        except DomainValidationError as exc:
            return render_template(
                "pmt/activity_form.html",
                activity=updated,
                errors=exc.errors,
                mode="edit",
                complexes=COMPLEXITIES,
                functions=INITIATING_FUNCTIONS,
                involved_functions=FUNCTIONS_INVOLVED,
            ), 422
    return render_template(
        "pmt/activity_form.html",
        activity=activity,
        errors={},
        mode="edit",
        complexes=COMPLEXITIES,
        functions=INITIATING_FUNCTIONS,
        involved_functions=FUNCTIONS_INVOLVED,
    )


@bp.get("/mature")
def mature():
    if current_role() == "User":
        abort(403, description="The User role cannot mature Maintenance Activities.")
    activity_id = request.args.get("id", "").strip()
    activity = pmt_service().get(activity_id) if activity_id else None
    if activity_id and activity is None:
        abort(404, description="The Maintenance Activity was not found.")
    return render_template("pmt/mature.html", activity=activity, activity_id=activity_id)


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
    activities = [
        activity for activity in pmt_service().list(**filters) if activity.lifecycle == "IL2"
    ]
    return render_template(
        "pmt/prioritization.html",
        activities=activities,
        filters=filters,
        compare_ids=session.get("pmt_compare_ids", []),
    )


@bp.post("/activities/<activity_id>/priority")
def priority_decision(activity_id):
    decision = request.form.get("decision", "")
    try:
        pmt_service().decide_priority(
            activity_id, decision, current_role(), request.form.get("comment", "")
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
    ids = session.setdefault("pmt_compare_ids", [])
    if request.method == "POST":
        action = request.form.get("action")
        activity_id = request.form.get("activity_id", "")
        slot = request.form.get("slot", "")
        if action == "add" and activity_id:
            if activity_id not in ids:
                if len(ids) < 2:
                    ids.append(activity_id)
                elif len(ids) == 2:
                    ids[1] = activity_id
        elif action == "replace" and slot in ("0", "1"):
            if len(ids) <= int(slot):
                ids.append(activity_id)
            else:
                ids[int(slot)] = activity_id
        elif action == "remove" and slot in ("0", "1"):
            index = int(slot)
            if index < len(ids):
                ids.pop(index)
        session["pmt_compare_ids"] = ids
    activities = [pmt_service().get(activity_id) for activity_id in ids]
    activities = [activity for activity in activities if activity is not None]
    return render_template(
        "pmt/compare.html",
        activities=activities,
        all_activities=pmt_service().list(),
    )


@bp.post("/api/local-activities")
@json_errors
def sync_local_activities():
    payload = request.get_json(silent=True) or {}
    activities = payload.get("activities")
    if not isinstance(activities, list):
        abort(400, description="Activities must be provided as a JSON list.")

    known_fields = set(MaintenanceActivity.__dataclass_fields__)
    created = []
    for item in activities:
        if not isinstance(item, dict) or not item.get("id"):
            continue
        if pmt_service().get(str(item["id"])):
            continue
        values = {key: value for key, value in item.items() if key in known_fields}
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


@bp.get("/where-used")
def where_used():
    activities = pmt_service().list(lifecycle="IL1.1")
    return render_template("pmt/where_used.html", activities=activities)


@bp.post("/where-used")
def create_where_used_request():
    activity_id = request.form.get("activity_id", "").strip()
    activity = pmt_service().get(activity_id)
    if activity is None:
        matches = [
            item
            for item in pmt_service().list(lifecycle="IL1.1")
            if item.title.strip().lower() == activity_id.lower()
        ]
        activity = matches[0] if len(matches) == 1 else None
    if activity is None or activity.lifecycle not in {"IL1.1", "IL1"}:
        abort(404, description="Select a unique IL1.1 Maintenance Activity.")

    requests = session.setdefault("pmt_analysis_requests", [])
    from app.pmt.domain import utc_now

    requests.append({"id": activity.id, "title": activity.title, "started_at": utc_now()})
    session["pmt_analysis_requests"] = requests
    return redirect(url_for("pmt.analysis_progress"))


@bp.get("/analysis-progress")
def analysis_progress():
    return render_template(
        "pmt/analysis_progress.html",
        analyses=session.get("pmt_analysis_requests", []),
    )
