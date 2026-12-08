import re
from datetime import date
from typing import Any

from flask import Blueprint, Flask, jsonify, request

from utils.vehicle_service import store as vehicle_service_store


def register_vehicle_routes(
    app: Flask,
    require_vehicle_api_key: Any,
    require_technician: Any,
    api_error: Any,
) -> None:
    vehicle_api = Blueprint("vehicle_service", __name__)

    def json_body():
        payload = request.get_json(silent=True)
        return payload if isinstance(payload, dict) else None

    def service_error(code: str, message: str, status: int = 400):
        return api_error(code, message, status)

    @vehicle_api.route("/vehicles/<string:registration_number>", methods=["GET"])
    @require_vehicle_api_key
    def get_vehicle_by_registration(registration_number):
        vehicle = vehicle_service_store.get_vehicle_by_registration(registration_number)
        if not vehicle:
            return service_error("VEHICLE_NOT_FOUND", "Vehicle was not found.", 404)
        return jsonify(vehicle), 200

    @vehicle_api.route("/vehicles/<string:vehicle_id>/recommended-services", methods=["GET"])
    @require_vehicle_api_key
    def get_recommended_services(vehicle_id):
        recommendations = vehicle_service_store.get_recommendations(vehicle_id)
        if recommendations is None:
            return service_error("VEHICLE_NOT_FOUND", "Vehicle was not found.", 404)
        return jsonify(recommendations), 200

    @vehicle_api.route("/services/<string:service_id>", methods=["GET"])
    @require_vehicle_api_key
    def get_vehicle_service(service_id):
        service = vehicle_service_store.get_service(service_id)
        if not service:
            return service_error("SERVICE_NOT_FOUND", "Service was not found.", 404)
        return jsonify(service), 200

    @vehicle_api.route("/workshops", methods=["GET"])
    @require_vehicle_api_key
    def get_workshops():
        postal_code = request.args.get("postalCode", "").strip()
        if not re.fullmatch(r"\d{5,10}", postal_code):
            return service_error("INVALID_POSTAL_CODE", "postalCode must contain 5 to 10 digits.")
        return jsonify(vehicle_service_store.list_workshops(postal_code)), 200

    @vehicle_api.route("/slot-availability", methods=["GET"])
    @require_vehicle_api_key
    def get_slot_availability():
        shop_id = request.args.get("shopID", "").strip()
        date_value = request.args.get("date", "")
        service_id = request.args.get("serviceId", "").strip()
        if not shop_id or not service_id:
            return service_error("MISSING_FIELDS", "shopID, date, and serviceId are required.")
        try:
            slot_date = date.fromisoformat(date_value)
            if slot_date.isoformat() != date_value:
                raise ValueError
        except ValueError:
            return service_error("INVALID_DATE", "date must use YYYY-MM-DD format.")
        slots, error = vehicle_service_store.list_slots(shop_id, slot_date, service_id)
        if error:
            return service_error(error, "Workshop or service was not found.", 404)
        return jsonify({"shopID": shop_id, "date": date_value, "serviceId": service_id, "slots": slots}), 200

    @vehicle_api.route("/workshops/<string:workshop_id>/slots", methods=["GET"])
    @require_vehicle_api_key
    def get_workshop_slots(workshop_id):
        date_value = request.args.get("date", "")
        service_id = request.args.get("serviceId", "").strip()
        try:
            slot_date = date.fromisoformat(date_value)
            if slot_date.isoformat() != date_value:
                raise ValueError
        except ValueError:
            return service_error("INVALID_DATE", "date must use YYYY-MM-DD format.")
        if not service_id:
            return service_error("SERVICE_ID_REQUIRED", "serviceId is required.")
        slots, error = vehicle_service_store.list_slots(workshop_id, slot_date, service_id)
        if error:
            return service_error(error, "Workshop or service was not found.", 404)
        return jsonify(slots), 200

    @vehicle_api.route("/bookings", methods=["POST"])
    @require_vehicle_api_key
    def create_vehicle_booking():
        payload = json_body()
        if payload is None:
            return service_error("INVALID_REQUEST", "A JSON object is required.")
        if "shopID" in payload:
            simple_service_ids = payload.get("serviceIds")
            service_ids = simple_service_ids.split(",") if isinstance(simple_service_ids, str) else simple_service_ids
            payload = {
                "vehicleId": payload.get("vehicleId"),
                "workshopId": payload.get("shopID"),
                "slotId": payload.get("slotId"),
                "serviceIds": service_ids,
                "customer": {
                    "name": payload.get("customerName"),
                    "email": payload.get("customerEmail"),
                    "phone": payload.get("customerPhone"),
                },
                "consentConfirmed": payload.get("consentConfirmed"),
            }
        required = ("vehicleId", "workshopId", "slotId", "serviceIds", "customer")
        if any(key not in payload for key in required):
            return service_error("MISSING_FIELDS", "vehicleId, workshopId, slotId, serviceIds, and customer are required.")
        if any(not isinstance(payload[key], str) or not payload[key].strip() for key in ("vehicleId", "workshopId", "slotId")):
            return service_error("INVALID_REQUEST", "vehicleId, workshopId, and slotId must be non-empty strings.")
        consent = payload.get("consentConfirmed")
        if consent is not True and not (isinstance(consent, str) and consent.strip().lower() == "true"):
            return service_error("CONSENT_REQUIRED", "consentConfirmed must be true.")
        service_ids = payload["serviceIds"]
        if not isinstance(service_ids, list) or not service_ids or any(not isinstance(item, str) or not item for item in service_ids):
            return service_error("INVALID_SERVICES", "serviceIds must be a non-empty list of service IDs.")
        if len(service_ids) != len(set(service_ids)):
            return service_error("INVALID_SERVICES", "serviceIds must not contain duplicates.")
        customer = payload["customer"]
        if not isinstance(customer, dict):
            return service_error("INVALID_CUSTOMER", "customer must be an object.")
        name = customer.get("name")
        email = customer.get("email")
        phone = customer.get("phone")
        if (
            not isinstance(name, str) or not name.strip()
            or not isinstance(email, str) or not email.strip()
            or not isinstance(phone, str) or not phone.strip()
        ):
            return service_error("INVALID_CUSTOMER", "Customer name, email, and phone are required.")
        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email.strip()):
            return service_error("INVALID_CUSTOMER", "Customer email is invalid.")
        booking_payload = {
            "vehicleId": payload["vehicleId"].strip(),
            "workshopId": payload["workshopId"].strip(),
            "slotId": payload["slotId"].strip(),
            "serviceIds": service_ids,
            "customer": {"name": name.strip(), "email": email.strip(), "phone": phone.strip()},
        }
        idempotency_key = request.headers.get("Idempotency-Key")
        booking, error, replayed = vehicle_service_store.create_booking(
            booking_payload,
            idempotency_key.strip() if idempotency_key and idempotency_key.strip() else None,
        )
        if error:
            status = 409 if error in {"SLOT_UNAVAILABLE", "IDEMPOTENCY_KEY_REUSED"} else 404
            message = "The selected slot is unavailable." if error == "SLOT_UNAVAILABLE" else "The booking could not be created."
            return service_error(error, message, status)
        response = jsonify(booking)
        response.status_code = 200 if replayed else 201
        return response

    @vehicle_api.route("/bookings/<string:booking_id>", methods=["GET"])
    @require_vehicle_api_key
    def get_vehicle_booking(booking_id):
        booking = vehicle_service_store.get_booking(booking_id)
        if not booking:
            return service_error("BOOKING_NOT_FOUND", "Booking was not found.", 404)
        return jsonify(booking), 200

    @vehicle_api.route("/bookings/<string:booking_id>/reschedule", methods=["PATCH"])
    @require_vehicle_api_key
    def reschedule_vehicle_booking(booking_id):
        payload = json_body()
        if payload is None or not isinstance(payload.get("slotId"), str):
            return service_error("INVALID_REQUEST", "slotId is required in a JSON object.")
        if payload.get("confirmationCaptured") is not True:
            return service_error("CONFIRMATION_REQUIRED", "confirmationCaptured must be true.")
        booking, error = vehicle_service_store.reschedule_booking(booking_id, payload["slotId"])
        if error:
            status = 404 if error == "BOOKING_NOT_FOUND" else 409
            return service_error(error, "Booking could not be rescheduled.", status)
        return jsonify(booking), 200

    @vehicle_api.route("/bookings/<string:booking_id>/cancel", methods=["POST"])
    @require_vehicle_api_key
    def cancel_vehicle_booking(booking_id):
        payload = json_body()
        if payload is None or payload.get("confirmedByCustomer") is not True:
            return service_error("CONFIRMATION_REQUIRED", "confirmedByCustomer must be true.")
        booking, error = vehicle_service_store.cancel_booking(booking_id)
        if error:
            status = 404 if error == "BOOKING_NOT_FOUND" else 409
            return service_error(error, "Booking could not be cancelled.", status)
        return jsonify(booking), 200

    @vehicle_api.route("/estimates", methods=["POST"])
    @require_vehicle_api_key
    def create_vehicle_estimate():
        payload = json_body()
        if payload is None:
            return service_error("INVALID_REQUEST", "A JSON object is required.")
        booking_id = payload.get("bookingId")
        vehicle_id = payload.get("vehicleId")
        service_ids = payload.get("serviceIds")
        if not isinstance(booking_id, str) or not isinstance(vehicle_id, str):
            return service_error("MISSING_FIELDS", "bookingId and vehicleId are required.")
        if not isinstance(service_ids, list) or any(not isinstance(item, str) for item in service_ids):
            return service_error("INVALID_SERVICES", "serviceIds must be a list of service IDs.")
        estimate, error = vehicle_service_store.create_estimate(booking_id, vehicle_id, service_ids)
        if error:
            status = 404 if error in {"BOOKING_NOT_FOUND", "VEHICLE_NOT_FOUND"} else 400
            return service_error(error, "The estimate does not match the booking.", status)
        return jsonify(estimate), 201

    @vehicle_api.route("/estimates/<string:estimate_id>/items", methods=["POST"])
    @require_vehicle_api_key
    @require_technician
    def add_vehicle_estimate_item(estimate_id):
        payload = json_body()
        if payload is None:
            return service_error("INVALID_REQUEST", "A JSON object is required.")
        item_type = payload.get("itemType")
        catalog_item_id = payload.get("catalogItemId")
        if not isinstance(item_type, str) or item_type not in {"service", "inspection", "part", "labour"} or not isinstance(catalog_item_id, str):
            return service_error("INVALID_ESTIMATE_ITEM", "itemType and catalogItemId are required.")
        reason = payload.get("reason", "")
        if not isinstance(reason, str):
            return service_error("INVALID_ESTIMATE_ITEM", "reason must be a string.")
        estimate, error = vehicle_service_store.add_estimate_item(estimate_id, {
            "itemType": item_type,
            "catalogItemId": catalog_item_id,
            "reason": reason,
        })
        if error:
            status = 404 if error in {"ESTIMATE_NOT_FOUND", "CATALOG_ITEM_NOT_FOUND"} else 409
            return service_error(error, "The estimate item could not be added.", status)
        return jsonify(estimate), 200

    @vehicle_api.route("/estimates/<string:estimate_id>/decision", methods=["POST"])
    @require_vehicle_api_key
    def decide_vehicle_estimate(estimate_id):
        payload = json_body()
        if payload is None:
            return service_error("INVALID_REQUEST", "A JSON object is required.")
        if payload.get("confirmationCaptured") is not True:
            return service_error("CONFIRMATION_REQUIRED", "confirmationCaptured must be true.")
        decision = payload.get("decision")
        if not isinstance(decision, str) or decision not in {"APPROVED", "PARTIALLY_APPROVED", "REJECTED", "CALLBACK_REQUESTED"}:
            return service_error("INVALID_ESTIMATE_DECISION", "decision is invalid.")
        for key in ("approvedItemIds", "rejectedItemIds"):
            if key in payload and (
                not isinstance(payload[key], list)
                or any(not isinstance(item_id, str) for item_id in payload[key])
            ):
                return service_error("INVALID_ITEM_DECISION", key + " must be a list of item IDs.")
        estimate, error = vehicle_service_store.decide_estimate(estimate_id, {
            "decision": decision,
            "approvedItemIds": payload.get("approvedItemIds", []),
            "rejectedItemIds": payload.get("rejectedItemIds", []),
        })
        if error:
            status = 404 if error == "ESTIMATE_NOT_FOUND" else 409 if error == "ESTIMATE_ALREADY_DECIDED" else 400
            return service_error(error, "The estimate decision could not be recorded.", status)
        return jsonify(estimate), 200

    @vehicle_api.route("/bookings/<string:booking_id>/status", methods=["PATCH"])
    @require_vehicle_api_key
    @require_technician
    def update_vehicle_booking_status(booking_id):
        payload = json_body()
        if payload is None or not isinstance(payload.get("status"), str):
            return service_error("INVALID_REQUEST", "status is required in a JSON object.")
        booking, error = vehicle_service_store.transition_status(booking_id, payload["status"])
        if error:
            status = 404 if error == "BOOKING_NOT_FOUND" else 409
            return service_error(error, "The booking status transition is not allowed.", status)
        return jsonify(booking), 200

    @vehicle_api.route("/bookings/<string:booking_id>/survey-eligibility", methods=["GET"])
    @require_vehicle_api_key
    def get_vehicle_survey_eligibility(booking_id):
        eligibility = vehicle_service_store.survey_eligibility(booking_id)
        if not eligibility:
            return service_error("BOOKING_NOT_FOUND", "Booking was not found.", 404)
        return jsonify(eligibility), 200

    app.register_blueprint(vehicle_api)
