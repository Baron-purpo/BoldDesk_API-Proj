import copy
import threading
from typing import Any, Callable, Dict, List, Optional

from flask import Blueprint, jsonify, request

from const.config import ORDERS
from utils.order_calculator import get_bulk_order_quote


_CURRENT_ORDERS: Dict[str, List[Dict[str, Any]]] = {}
_CURRENT_ORDERS_LOCK = threading.Lock()


def set_current_orders(orders_map: Dict[str, List[Dict[str, Any]]]) -> None:
    global _CURRENT_ORDERS
    with _CURRENT_ORDERS_LOCK:
        _CURRENT_ORDERS = copy.deepcopy(orders_map)


def get_current_orders() -> Dict[str, List[Dict[str, Any]]]:
    with _CURRENT_ORDERS_LOCK:
        return copy.deepcopy(_CURRENT_ORDERS)


def get_orders_for_user(email: str) -> List[Dict[str, Any]]:
    with _CURRENT_ORDERS_LOCK:
        return copy.deepcopy(_CURRENT_ORDERS.get(email, []))


def set_orders_for_user(email: str, orders: List[Dict[str, Any]]) -> None:
    with _CURRENT_ORDERS_LOCK:
        _CURRENT_ORDERS[email] = copy.deepcopy(orders)


def add_order_for_user(email: str, order: Dict[str, Any]) -> None:
    with _CURRENT_ORDERS_LOCK:
        _CURRENT_ORDERS.setdefault(email, []).append(copy.deepcopy(order))


def find_order_for_user(email: str, order_id: str) -> Optional[Dict[str, Any]]:
    with _CURRENT_ORDERS_LOCK:
        orders = _CURRENT_ORDERS.get(email, [])
        for order in orders:
            if order.get("id") == order_id:
                return copy.deepcopy(order)
    return None


def update_order_for_user(email: str, order_id: str, updates: Dict[str, Any]) -> bool:
    with _CURRENT_ORDERS_LOCK:
        orders = _CURRENT_ORDERS.get(email)
        if not orders:
            return False
        for index, order in enumerate(orders):
            if order.get("id") == order_id:
                updated = dict(order)
                updated.update(updates)
                orders[index] = copy.deepcopy(updated)
                return True
    return False


def remove_order_for_user(email: str, order_id: str) -> bool:
    with _CURRENT_ORDERS_LOCK:
        orders = _CURRENT_ORDERS.get(email)
        if not orders:
            return False
        for index, order in enumerate(orders):
            if order.get("id") == order_id:
                del orders[index]
                if not orders:
                    _CURRENT_ORDERS.pop(email, None)
                return True
    return False


def recalc_order_total(order: Dict[str, Any]) -> float:
    total = 0.0
    for item in order.get("items", []):
        price = float(item.get("price", 0) or 0)
        quantity = int(item.get("quantity", 0) or 0)
        item["subtotal"] = round(price * quantity, 2)
        total += item["subtotal"]
    return round(total, 2)


def clear_orders_for_user(email: str) -> None:
    with _CURRENT_ORDERS_LOCK:
        _CURRENT_ORDERS.pop(email, None)


def clear_all_orders() -> None:
    with _CURRENT_ORDERS_LOCK:
        _CURRENT_ORDERS.clear()


for order_entry in ORDERS:
    for email, orders in order_entry.items():
        set_orders_for_user(email, orders)


def register_order_routes(
    api_blueprint: Blueprint,
    require_api_key: Callable[..., Any],
    get_current_user: Callable[[], Any],
) -> None:
    order = Blueprint("order", __name__, url_prefix="/order")

    @api_blueprint.route("/orders", methods=["GET"])
    @require_api_key
    def get_orders():
        user = get_current_user()
        if not user:
            return jsonify({"error": "No user logged in"}), 401
        return jsonify(get_orders_for_user(user["email"])), 200

    @order.route("/status", methods=["GET"])
    @require_api_key
    def get_order_status():
        try:
            order_id = request.args.get("order_id")
            if not order_id:
                return jsonify({"error": "Missing order_id parameter"}), 400
            user = get_current_user()
            if not user:
                return jsonify({"error": "No user logged in"}), 401
            existing = find_order_for_user(user["email"], order_id)
            if not existing:
                return jsonify({"error": "Order not found"}), 404
            return jsonify({"status": existing["status"]}), 200
        except Exception as error:
            print(f"Error fetching order status: {error}")
            return jsonify({"error": "Internal server error"}), 500

    @order.route("/calculate-bulk", methods=["POST"])
    @require_api_key
    def calculate_bulk_order():
        try:
            data = request.get_json(silent=True)
            if not data or "items" not in data:
                return jsonify({"error": "Missing items list in request"}), 400
            items = data["items"]
            if not isinstance(items, list):
                return jsonify({"error": "Items must be a list"}), 400

            processed_items: List[Dict[str, Any]] = []
            for index, item in enumerate(items):
                if not isinstance(item, dict):
                    return jsonify({"error": f"Item at index {index} must be an object"}), 400
                name = item.get("name")
                raw_quantity = item.get("quantity")
                if not isinstance(name, str) or not name.strip():
                    return jsonify({"error": f"Invalid or missing name for item at index {index}"}), 400
                try:
                    if raw_quantity is None:
                        return jsonify({"error": f"Invalid quantity for item \"{name}\""}), 400
                    quantity_number = float(raw_quantity)
                    if quantity_number <= 0:
                        return jsonify({"error": f"Quantity must be a positive number for item \"{name}\""}), 400
                    processed_items.append({
                        "name": name.strip(),
                        "quantity": int(quantity_number),
                    })
                except (TypeError, ValueError):
                    return jsonify({"error": f"Invalid quantity for item \"{name}\""}), 400

            if not processed_items:
                return jsonify({"error": "No valid items provided"}), 400
            return jsonify(get_bulk_order_quote(processed_items)), 200
        except Exception as error:
            print(f"Error calculating bulk order: {error}")
            return jsonify({"error": "Internal server error"}), 500

    @order.route("/update-shipping", methods=["POST"])
    @require_api_key
    def update_shipping_address():
        try:
            user = get_current_user()
            if not user:
                return jsonify({"error": "No user logged in"}), 401
            data = request.get_json()
            if not data or "shipping_address" not in data:
                return jsonify({"error": "Missing shipping_address in request"}), 400
            new_address = data["shipping_address"].strip()
            if not new_address:
                return jsonify({"error": "Shipping address cannot be empty"}), 400
            order_id = data.get("order_id", "").strip()
            if not order_id:
                return jsonify({"error": "Missing order_id in request"}), 400
            if not find_order_for_user(user["email"], order_id):
                return jsonify({"error": "Order not found"}), 404
            if not update_order_for_user(user["email"], order_id, {"shipping_address": new_address}):
                return jsonify({"error": "Failed to update shipping address"}), 500
            return jsonify({
                "message": "Shipping address updated successfully",
                "order_id": order_id,
                "new_shipping_address": new_address,
            }), 200
        except Exception as error:
            print(f"Error updating shipping address: {error}")
            return jsonify({"error": "Internal server error"}), 500

    @order.route("/put_order/<string:order_id>", methods=["PUT"])
    @require_api_key
    def put_order(order_id: str):
        user = get_current_user()
        if not user:
            return jsonify({"error": "No user logged in"}), 401
        payload = request.get_json(silent=True)
        if not payload or not isinstance(payload, dict):
            return jsonify({"error": "JSON object required"}), 400
        if "items" not in payload or not isinstance(payload["items"], list):
            return jsonify({"error": "items (list) required for full replace"}), 400
        if not find_order_for_user(user["email"], order_id):
            return jsonify({"error": "Order not found"}), 404
        new_order = dict(payload)
        new_order["id"] = order_id
        if "order_total" not in new_order:
            new_order["order_total"] = recalc_order_total(new_order)
        else:
            recalc_order_total(new_order)
        if not update_order_for_user(user["email"], order_id, new_order):
            return jsonify({"error": "Failed to replace order"}), 500
        return jsonify(find_order_for_user(user["email"], order_id)), 200

    api_blueprint.register_blueprint(order)
