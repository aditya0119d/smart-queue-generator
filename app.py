import csv
import io
import os
from datetime import date, datetime, timedelta, timezone

from flask import Flask, Response, jsonify, render_template, request, send_from_directory
from dotenv import load_dotenv
import psycopg

from database.connection import get_connection
from database.models import initialize_database
from database.operations import get_all_tokens, get_waiting_tokens
from modules.analytics import (
    get_average_service_time,
    get_category_analytics,
    get_daily_analytics,
    get_hourly_analytics,
)
from modules.queue_manager import (
    call_next,
    get_current_token,
    get_next_tokens,
    get_queue_position,
    get_waiting_queue,
)
from modules.service_manager import (
    cancel_token,
    get_service_history,
    mark_served,
    skip_token,
)
from modules.token_manager import generate_token, get_daily_tokens

load_dotenv()

app = Flask(__name__)

app.config["SECRET_KEY"] = os.getenv(
    "SECRET_KEY",
    "development-only-secret"
)

_database_ready = False


def ensure_database():
    global _database_ready
    if not _database_ready:
        initialize_database()
        _database_ready = True


def local_today():
    india_timezone = timezone(timedelta(hours=5, minutes=30))
    return datetime.now(india_timezone).date()


@app.before_request
def prepare_database():
    endpoint = request.endpoint or ""
    if endpoint.startswith("api") or endpoint.startswith("export"):
        ensure_database()


@app.errorhandler(ValueError)
def handle_missing_database(error):
    if request.path.startswith("/api") or request.path.startswith("/export"):
        return jsonify({
            "error": "Database is not configured",
            "details": str(error),
        }), 503
    return render_template("error.html", message=str(error)), 503


@app.route("/")
def home():
    return render_template("index.html")


@app.route("/operator")
def operator():
    return render_template("operator.html")


@app.route("/display")
def public_display():
    return render_template("display.html")


@app.route("/history")
def history_page():
    return render_template("history.html", today=local_today().isoformat())


@app.route("/analytics")
def analytics_page():
    return render_template("analytics.html")


@app.route("/health")
def health():
    try:
        with get_connection() as connection:
            connection.execute("SELECT 1")
    except (ValueError, psycopg.Error):
        app.logger.exception("Health check could not connect to the database.")
        return jsonify({"status": "error", "db": "disconnected"}), 503

    return jsonify({"status": "ok", "db": "connected"})


@app.route("/api/status")
def api_status():
    waiting = get_waiting_queue()
    return jsonify({
        "daily": get_daily_analytics(),
        "waiting": [
            {**token, "queue_position": position}
            for position, token in enumerate(waiting, start=1)
        ],
        "current": get_current_token(),
        "next": get_next_tokens(5),
    })


@app.route("/api/tokens", methods=["POST"])
def api_generate_token():
    payload = request.get_json(silent=True) or request.form
    category = str(payload.get("category", "General")).strip()
    token = generate_token(category)
    token["queue_position"] = get_queue_position(token["id"]) or 1
    return jsonify(token), 201


@app.route("/api/tokens/daily")
def api_daily_tokens():
    return jsonify(get_daily_tokens())


@app.route("/api/queue/call-next", methods=["POST"])
def api_call_next():
    try:
        token = call_next()
        if token is None:
            return jsonify({"message": "No waiting tokens"}), 404
        return jsonify(token)
    except ValueError as error:
        return jsonify({"error": str(error)}), 409


def update_token(token_id, status):
    try:
        if status == "served":
            mark_served(token_id)
        elif status == "skipped":
            skip_token(token_id)
        elif status == "cancelled":
            cancel_token(token_id)
        else:
            return jsonify({"error": "Invalid token status"}), 400
        return jsonify({"success": True})
    except ValueError as error:
        return jsonify({"error": str(error)}), 404 if str(error) == "Token not found." else 409


@app.route("/api/tokens/<int:token_id>/served", methods=["POST"])
def api_mark_served(token_id):
    return update_token(token_id, "served")


@app.route("/api/tokens/<int:token_id>/skip", methods=["POST"])
def api_skip_token(token_id):
    return update_token(token_id, "skipped")


@app.route("/api/tokens/<int:token_id>/cancel", methods=["POST"])
def api_cancel_token(token_id):
    return update_token(token_id, "cancelled")


@app.route("/api/history")
def api_history():
    selected_date = request.args.get("date")
    if selected_date:
        try:
            selected_date = date.fromisoformat(selected_date)
        except ValueError:
            return jsonify({"error": "Date must use YYYY-MM-DD format."}), 400
    else:
        selected_date = local_today()

    return jsonify({
        "date": selected_date.isoformat(),
        "history": get_service_history(selected_date),
    })


@app.route("/api/analytics")
def api_analytics():
    return jsonify({
        "daily": get_daily_analytics(),
        "categories": get_category_analytics(),
        "average_service_seconds": get_average_service_time(),
        "hourly": get_hourly_analytics(),
    })


@app.route("/api/export/tokens")
def export_tokens():
    tokens = get_all_tokens()
    output = io.StringIO()
    fieldnames = [
        "id",
        "token_number",
        "token_label",
        "category",
        "status",
        "created_at",
        "called_at",
        "completed_at",
    ]
    writer = csv.DictWriter(output, fieldnames=fieldnames)
    writer.writeheader()
    for token in tokens:
        writer.writerow({field: token.get(field) for field in fieldnames})

    return Response(
        output.getvalue(),
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment; filename=tokens.csv"},
    )


# Serve CSS locally.
# On Vercel, public assets are served through its static asset system.
@app.route("/css/<path:filename>")
def serve_css(filename):
    return send_from_directory("public/css", filename)


@app.route("/js/<path:filename>")
def serve_js(filename):
    return send_from_directory("public/js", filename)


if __name__ == "__main__":
    app.run(debug=True)