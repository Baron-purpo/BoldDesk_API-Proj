import os
import threading
import uuid
from datetime import datetime
from functools import wraps

import flask_cors
from flask import Blueprint, Flask, jsonify, render_template, request, send_from_directory
from waitress import serve

from const.config import INVOICES, ITEMS
from utils.order_routes import register_order_routes
from utils.vehicle_routes import register_vehicle_routes


API_KEY = os.getenv("X-API-KEY") or "<API_KEY>"
ADMIN_API_KEY = os.getenv("ADMIN_API_KEY")
ALLOWED_KEYS = {key for key in (API_KEY, ADMIN_API_KEY) if key}


def is_valid_api_key(key: str | None) -> bool:
    return bool(key and key in ALLOWED_KEYS)


def require_api_key(view_func):
    @wraps(view_func)
    def wrapped(*args, **kwargs):
        key = request.headers.get("X-API-KEY")
        if not is_valid_api_key(key):
            app.logger.debug("API key invalid or missing: %s", key)
            return jsonify({"error": "Invalid or missing API key"}), 401
        return view_func(*args, **kwargs)
    return wrapped


def _vehicle_api_error(code: str, message: str, status: int, details=None):
    return jsonify({
        "error": {
            "code": code,
            "message": message,
            "details": details or [],
            "requestId": request.headers.get("X-Request-ID") or uuid.uuid4().hex,
        }
    }), status


def require_vehicle_api_key(view_func):
    @wraps(view_func)
    def wrapped(*args, **kwargs):
        if not is_valid_api_key(request.headers.get("X-API-KEY")):
            return _vehicle_api_error("UNAUTHORIZED", "A valid API key is required.", 401)
        return view_func(*args, **kwargs)
    return wrapped


def require_technician(view_func):
    @wraps(view_func)
    def wrapped(*args, **kwargs):
        if not ADMIN_API_KEY or ADMIN_API_KEY == API_KEY:
            return _vehicle_api_error(
                "TECHNICIAN_AUTH_NOT_CONFIGURED",
                "Technician authorization is not configured.",
                503,
            )
        if request.headers.get("X-API-KEY") != ADMIN_API_KEY:
            return _vehicle_api_error(
                "TECHNICIAN_AUTHORIZATION_REQUIRED",
                "A technician API key is required.",
                403,
            )
        return view_func(*args, **kwargs)
    return wrapped


_CURRENT_USER = None
_CURRENT_USER_LOCK = threading.Lock()


def set_current_user(user_obj):
    global _CURRENT_USER
    with _CURRENT_USER_LOCK:
        _CURRENT_USER = user_obj


def get_current_user():
    with _CURRENT_USER_LOCK:
        if _CURRENT_USER:
            return _CURRENT_USER
        return {
            "email": "anto.sf3688@gmail.com",
            "password": "password",
        }


def clear_current_user():
    global _CURRENT_USER
    with _CURRENT_USER_LOCK:
        _CURRENT_USER = None


def create_new_invoice():
    curr_inv = INVOICES[0]["invoices"]
    return {
        "invoice_id": "INV" + str(10000 + len(curr_inv) + 1),
        "status": "pending",
        "amount": 100.00,
        "created_at": datetime.now().isoformat(),
    }


app = Flask(__name__, static_folder="build", template_folder="build")
flask_cors.CORS(app)

api = Blueprint("api", __name__, url_prefix="/api")


@api.route("/items", methods=["GET"])
@require_api_key
def get_items():
    return jsonify(ITEMS)


@api.route("/items/<string:item_id>", methods=["GET"])
@require_api_key
def get_item(item_id):
    for item in ITEMS:
        if item["id"] == item_id:
            return jsonify(item)
    return jsonify({"error": "Item not found"}), 404


@api.route("/items/search", methods=["GET"])
@require_api_key
def search_items():
    query = request.args.get("q", "").lower()
    if not query:
        return jsonify({"error": "Missing search query"}), 400
    results = [
        item for item in ITEMS
        if query in item["name"].lower() or query in item["category"].lower()
    ]
    return jsonify(results)


@api.route("/test-connectivity", methods=["POST"])
@require_api_key
def test_api_connectivity():
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return _vehicle_api_error(
            "INVALID_JSON",
            "Request body must be a JSON object.",
            400,
        )

    expected_types = {
        "stringValue": str,
        "arrayValue": list,
        "booleanValue": bool,
    }
    invalid_fields = [
        {
            "field": field,
            "expected": expected_type.__name__,
            "received": type(payload[field]).__name__ if field in payload else "missing",
        }
        for field, expected_type in expected_types.items()
        if type(payload.get(field)) is not expected_type
    ]
    if invalid_fields:
        return _vehicle_api_error(
            "INVALID_FIELD_TYPES",
            "Provide stringValue as a string, arrayValue as an array, and booleanValue as a boolean.",
            400,
            invalid_fields,
        )

    return jsonify({
        "success": True,
        "contentType": request.content_type,
        "received": {field: payload[field] for field in expected_types},
        "receivedTypes": {
            "stringValue": "string",
            "arrayValue": "array",
            "booleanValue": "boolean",
        },
    }), 200


@api.route("/invoice/create", methods=["POST"])
@require_api_key
def create_invoice():
    return jsonify({"invoice_id": create_new_invoice()}), 200


@api.route("/invoice/fetch", methods=["GET"])
@require_api_key
def fetch_invoice():
    curr_invoices = INVOICES[0]["invoices"]
    if not curr_invoices:
        return jsonify({"error": "No invoices found"}), 400
    return jsonify(curr_invoices), 200


@api.route("/key", methods=["GET"])
def get_api_key():
    return API_KEY


@app.route("/static/images/<path:filename>")
def serve_product_image(filename):
    try:
        return send_from_directory("images", filename)
    except Exception:
        return send_from_directory("images", "default-product.png")


@app.route("/logout", methods=["POST"])
@require_api_key
def logout():
    user = get_current_user()
    if user:
        clear_current_user()
        return jsonify({"status": "ok"}), 200
    return jsonify({"error": "No user logged in"}), 401


@app.route("/login_user", methods=["POST"])
@require_api_key
def login():
    try:
        data = request.get_json(silent=True) or {}
        email = data.get("email", "").strip()
        password = data.get("password", "")
        if not email or not password:
            return jsonify({"error": "Email / Password is missing."}), 400
        if "@" not in email or "." not in email.split("@")[-1]:
            return jsonify({"error": "Invalid email format."}), 400

        set_current_user({"email": email, "password": password})
        print(f"User logged in: {email}")
        return jsonify({"status": "ok", "user": {"email": email}}), 200
    except Exception as error:
        print(f"Login error: {error}")
        return jsonify({"error": "Internal server error"}), 500


register_order_routes(api, require_api_key, get_current_user)
app.register_blueprint(api)
register_vehicle_routes(
    app,
    require_vehicle_api_key,
    require_technician,
    _vehicle_api_error,
)


@app.route("/", defaults={"path": ""})
@app.route("/<path:path>")
def serve_frontend(path):
    try:
        if path:
            return send_from_directory("build", path)
    except Exception:
        pass
    return render_template("index.html")


if __name__ == "__main__":
    print("Server started")
    print("Visiting http://localhost:8080")
    serve(app, host="0.0.0.0", port=8080)
