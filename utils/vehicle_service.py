import copy
import re
import threading
import uuid
from datetime import date, datetime, time, timedelta
from decimal import Decimal, ROUND_HALF_UP
from typing import Any, Dict, List, Optional, Tuple


TAX_RATE = Decimal("0.10")


def _money(cents: int) -> float:
    return float((Decimal(cents) / Decimal(100)).quantize(Decimal("0.01")))


class VehicleServiceStore:
    def __init__(self) -> None:
        self.lock = threading.RLock()
        self.reset()

    def reset(self) -> None:
        with self.lock:
            tomorrow = date.today() + timedelta(days=2)
            self.vehicles = {
                "VEH001": {
                    "id": "VEH001",
                    "registrationNumber": "KA03AB1234",
                    "make": "Tata",
                    "model": "Nexon",
                    "year": 2022,
                    "active": True,
                },
                "VEH002": {
                    "id": "VEH002",
                    "registrationNumber": "MH12CD5678",
                    "make": "Maruti Suzuki",
                    "model": "Swift",
                    "year": 2021,
                    "active": True,
                },
                "VEH003": {
                    "id": "VEH003",
                    "registrationNumber": "KA05MN3482",
                    "make": "Hyundai",
                    "model": "i20",
                    "year": 2020,
                    "active": True,
                },
                "VEH004": {
                    "id": "VEH004",
                    "registrationNumber": "TN10XY7788",
                    "make": "Honda",
                    "model": "City",
                    "year": 2023,
                    "active": True,
                },
                "VEH005": {
                    "id": "VEH005",
                    "registrationNumber": "MH14PQ9021",
                    "make": "Mahindra",
                    "model": "XUV300",
                    "year": 2021,
                    "active": True,
                },
            }
            self.services = {
                "SVC001": {
                    "id": "SVC001",
                    "name": "Periodic maintenance",
                    "description": "Routine inspection and maintenance for the vehicle.",
                    "inclusions": ["Engine oil replacement", "General inspection"],
                    "exclusions": ["Replacement parts not listed as inclusions"],
                    "base_price_cents": 450000,
                    "currency": "INR",
                    "durationMinutes": 120,
                    "active": True,
                },
                "SVC002": {
                    "id": "SVC002",
                    "name": "Brake inspection",
                    "description": "Inspection of brake components and operation.",
                    "inclusions": ["Brake pad inspection", "Brake system check"],
                    "exclusions": ["Replacement parts and repairs"],
                    "base_price_cents": 180000,
                    "currency": "INR",
                    "durationMinutes": 60,
                    "active": True,
                },
                "SVC003": {
                    "id": "SVC003",
                    "name": "Wheel alignment",
                    "description": "Four-wheel alignment measurement and adjustment.",
                    "inclusions": ["Alignment measurement", "Adjustment"],
                    "exclusions": ["Tyre replacement"],
                    "base_price_cents": 120000,
                    "currency": "INR",
                    "durationMinutes": 45,
                    "active": True,
                },
                "SVC004": {
                    "id": "SVC004",
                    "name": "Battery health check",
                    "description": "Battery condition and charging-system inspection.",
                    "inclusions": ["Battery health test", "Charging-system check"],
                    "exclusions": ["Battery replacement"],
                    "base_price_cents": 50000,
                    "currency": "INR",
                    "durationMinutes": 30,
                    "active": True,
                },
                "SVC005": {
                    "id": "SVC005",
                    "name": "Air conditioning service",
                    "description": "Inspection and servicing of the vehicle air conditioning system.",
                    "inclusions": ["Vent temperature check", "System inspection"],
                    "exclusions": ["Compressor and refrigerant replacement"],
                    "base_price_cents": 250000,
                    "currency": "INR",
                    "durationMinutes": 90,
                    "active": True,
                },
                "SVC006": {
                    "id": "SVC006",
                    "name": "Tyre rotation",
                    "description": "Rotation of serviceable tyres to promote even wear.",
                    "inclusions": ["Tyre rotation", "Pressure check"],
                    "exclusions": ["Tyre replacement", "Wheel alignment"],
                    "base_price_cents": 80000,
                    "currency": "INR",
                    "durationMinutes": 45,
                    "active": True,
                },
            }
            self.recommendations = {
                "VEH001": [
                    {"serviceId": "SVC001", "reason": "Maintenance is due based on the vehicle profile.", "mandatory": True},
                    {"serviceId": "SVC002", "reason": "Recommended as part of a routine safety inspection.", "mandatory": False},
                ],
                "VEH002": [
                    {"serviceId": "SVC001", "reason": "Periodic maintenance is recommended.", "mandatory": False},
                    {"serviceId": "SVC003", "reason": "Check alignment during the next service.", "mandatory": False},
                ],
                "VEH003": [
                    {"serviceId": "SVC001", "reason": "Periodic maintenance is recommended.", "mandatory": False},
                    {"serviceId": "SVC004", "reason": "A battery health check is recommended.", "mandatory": False},
                ],
                "VEH004": [
                    {"serviceId": "SVC005", "reason": "Check the air conditioning system during routine service.", "mandatory": False},
                    {"serviceId": "SVC003", "reason": "Wheel alignment inspection is recommended.", "mandatory": False},
                ],
                "VEH005": [
                    {"serviceId": "SVC001", "reason": "Periodic maintenance is recommended.", "mandatory": False},
                    {"serviceId": "SVC006", "reason": "Tyre rotation can help maintain even tyre wear.", "mandatory": False},
                ],
            }
            self.workshops = {
                "WKS001": {
                    "id": "WKS001",
                    "name": "Central Auto Care",
                    "postalCode": "560001",
                    "address": "10 Service Road, Bengaluru",
                    "active": True,
                },
                "WKS002": {
                    "id": "WKS002",
                    "name": "Northside Motors",
                    "postalCode": "560002",
                    "address": "25 Workshop Avenue, Bengaluru",
                    "active": True,
                },
                "WKS003": {
                    "id": "WKS003",
                    "name": "Southside Service Hub",
                    "postalCode": "560001",
                    "address": "3 Garage Lane, Bengaluru",
                    "active": True,
                },
                "WKS004": {
                    "id": "WKS004",
                    "name": "East Bengaluru Auto Care",
                    "postalCode": "560048",
                    "address": "18 Outer Ring Road, Bengaluru",
                    "active": True,
                },
                "WKS005": {
                    "id": "WKS005",
                    "name": "Whitefield Motors",
                    "postalCode": "560066",
                    "address": "42 Main Road, Bengaluru",
                    "active": True,
                },
                "WKS006": {
                    "id": "WKS006",
                    "name": "Mysuru Road Service Centre",
                    "postalCode": "560039",
                    "address": "7 Industrial Link Road, Bengaluru",
                    "active": True,
                },
            }
            start = datetime.combine(tomorrow, time(10, 0))
            self.slots = {
                "SLT001": {
                    "id": "SLT001", "workshopId": "WKS001",
                    "startAt": start.isoformat(), "endAt": (start + timedelta(hours=2)).isoformat(),
                    "capacity": 1, "reservedCount": 0, "active": True,
                },
                "SLT002": {
                    "id": "SLT002", "workshopId": "WKS001",
                    "startAt": (start + timedelta(hours=3)).isoformat(),
                    "endAt": (start + timedelta(hours=5)).isoformat(),
                    "capacity": 2, "reservedCount": 0, "active": True,
                },
                "SLT003": {
                    "id": "SLT003", "workshopId": "WKS001",
                    "startAt": (start + timedelta(hours=6)).isoformat(),
                    "endAt": (start + timedelta(hours=8)).isoformat(),
                    "capacity": 1, "reservedCount": 0, "active": True,
                },
                "SLT004": {
                    "id": "SLT004", "workshopId": "WKS002",
                    "startAt": start.isoformat(), "endAt": (start + timedelta(hours=2)).isoformat(),
                    "capacity": 5, "reservedCount": 0, "active": True,
                },
                "SLT005": {
                    "id": "SLT005", "workshopId": "WKS003",
                    "startAt": (start + timedelta(hours=3)).isoformat(),
                    "endAt": (start + timedelta(hours=5)).isoformat(),
                    "capacity": 3, "reservedCount": 0, "active": True,
                },
                "SLT006": {
                    "id": "SLT006", "workshopId": "WKS003",
                    "startAt": (start + timedelta(hours=6)).isoformat(),
                    "endAt": (start + timedelta(hours=8)).isoformat(),
                    "capacity": 7, "reservedCount": 0, "active": True,
                },
                "SLT007": {
                    "id": "SLT007", "workshopId": "WKS002",
                    "startAt": (start + timedelta(days=1)).isoformat(),
                    "endAt": (start + timedelta(days=1, hours=2)).isoformat(),
                    "capacity": 4, "reservedCount": 0, "active": True,
                },
                "SLT008": {
                    "id": "SLT008", "workshopId": "WKS004",
                    "startAt": start.isoformat(), "endAt": (start + timedelta(hours=2)).isoformat(),
                    "capacity": 4, "reservedCount": 0, "active": True,
                },
                "SLT009": {
                    "id": "SLT009", "workshopId": "WKS004",
                    "startAt": (start + timedelta(days=1)).isoformat(),
                    "endAt": (start + timedelta(days=1, hours=2)).isoformat(),
                    "capacity": 3, "reservedCount": 0, "active": True,
                },
                "SLT010": {
                    "id": "SLT010", "workshopId": "WKS005",
                    "startAt": (start + timedelta(hours=3)).isoformat(),
                    "endAt": (start + timedelta(hours=5)).isoformat(),
                    "capacity": 5, "reservedCount": 0, "active": True,
                },
                "SLT011": {
                    "id": "SLT011", "workshopId": "WKS005",
                    "startAt": (start + timedelta(days=1, hours=3)).isoformat(),
                    "endAt": (start + timedelta(days=1, hours=5)).isoformat(),
                    "capacity": 4, "reservedCount": 0, "active": True,
                },
                "SLT012": {
                    "id": "SLT012", "workshopId": "WKS006",
                    "startAt": (start + timedelta(hours=6)).isoformat(),
                    "endAt": (start + timedelta(hours=8)).isoformat(),
                    "capacity": 4, "reservedCount": 0, "active": True,
                },
                "SLT013": {
                    "id": "SLT013", "workshopId": "WKS006",
                    "startAt": (start + timedelta(days=1, hours=6)).isoformat(),
                    "endAt": (start + timedelta(days=1, hours=8)).isoformat(),
                    "capacity": 3, "reservedCount": 0, "active": True,
                },
            }
            existing_workshop_dates = {
                (slot["workshopId"], datetime.fromisoformat(slot["startAt"]).date())
                for slot in self.slots.values()
            }
            next_slot_number = max(int(slot_id[3:]) for slot_id in self.slots) + 1
            for day_offset in range(1, 31):
                slot_date = date.today() + timedelta(days=day_offset)
                for workshop in self.workshops.values():
                    if not workshop["active"] or (workshop["id"], slot_date) in existing_workshop_dates:
                        continue
                    for start_hour in (10, 14):
                        slot_start = datetime.combine(slot_date, time(start_hour, 0))
                        slot_id = f"SLT{next_slot_number:03d}"
                        self.slots[slot_id] = {
                            "id": slot_id,
                            "workshopId": workshop["id"],
                            "startAt": slot_start.isoformat(),
                            "endAt": (slot_start + timedelta(hours=2)).isoformat(),
                            "capacity": 4,
                            "reservedCount": 0,
                            "active": True,
                        }
                        next_slot_number += 1
            self.bookings: Dict[str, Dict[str, Any]] = {}
            self.estimates: Dict[str, Dict[str, Any]] = {}
            self.idempotency: Dict[str, Tuple[str, str]] = {}
            self.audit_records: List[Dict[str, Any]] = []
            self.extra_catalog = {
                "INS001": {"itemType": "inspection", "name": "Diagnostic inspection", "description": "Technician diagnostic inspection.", "price_cents": 90000, "durationMinutes": 30},
                "PRT001": {"itemType": "part", "name": "Cabin air filter", "description": "Replacement cabin air filter.", "price_cents": 65000, "durationMinutes": 0},
                "LAB001": {"itemType": "labour", "name": "Additional labour", "description": "Additional technician labour.", "price_cents": 75000, "durationMinutes": 60},
            }

    def _active_slot(self, slot: Dict[str, Any]) -> bool:
        return bool(slot["active"]) and datetime.fromisoformat(slot["startAt"]) > datetime.now()

    def get_vehicle(self, vehicle_id: str) -> Optional[Dict[str, Any]]:
        with self.lock:
            vehicle = self.vehicles.get(vehicle_id)
            return copy.deepcopy(vehicle) if vehicle else None

    def get_vehicle_by_registration(self, registration_number: str) -> Optional[Dict[str, Any]]:
        normalized = re.sub(r"\s+", "", registration_number).upper()
        with self.lock:
            vehicle = next(
                (item for item in self.vehicles.values() if item["registrationNumber"] == normalized),
                None,
            )
            return copy.deepcopy(vehicle) if vehicle else None

    def get_service(self, service_id: str) -> Optional[Dict[str, Any]]:
        with self.lock:
            service = self.services.get(service_id)
            if not service:
                return None
            result = copy.deepcopy(service)
            result["indicativeBasePrice"] = _money(result.pop("base_price_cents"))
            return result

    def get_recommendations(self, vehicle_id: str) -> Optional[List[Dict[str, Any]]]:
        with self.lock:
            if vehicle_id not in self.vehicles:
                return None
            result = []
            for recommendation in self.recommendations.get(vehicle_id, []):
                service = self.services[recommendation["serviceId"]]
                result.append({
                    "serviceId": service["id"],
                    "name": service["name"],
                    "reason": recommendation["reason"],
                    "durationMinutes": service["durationMinutes"],
                    "mandatory": recommendation["mandatory"],
                })
            return copy.deepcopy(result)

    def list_workshops(self, postal_code: str) -> List[Dict[str, Any]]:
        with self.lock:
            result = []
            for workshop in self.workshops.values():
                if not workshop["active"]:
                    continue
                exact = workshop["postalCode"] == postal_code
                nearby = workshop["postalCode"][:3] == postal_code[:3]
                if exact or nearby:
                    item = copy.deepcopy(workshop)
                    item["matchType"] = "MATCHING" if exact else "NEARBY"
                    result.append(item)
            return result

    def list_slots(self, workshop_id: str, slot_date: date, service_id: str) -> Tuple[Optional[List[Dict[str, Any]]], Optional[str]]:
        with self.lock:
            if workshop_id not in self.workshops:
                return None, "WORKSHOP_NOT_FOUND"
            if not self.workshops[workshop_id]["active"]:
                return None, "WORKSHOP_INACTIVE"
            if service_id not in self.services:
                return None, "SERVICE_NOT_FOUND"
            results = []
            for slot in self.slots.values():
                if slot["workshopId"] != workshop_id or datetime.fromisoformat(slot["startAt"]).date() != slot_date:
                    continue
                if not self._active_slot(slot):
                    continue
                item = copy.deepcopy(slot)
                item["available"] = item["reservedCount"] < item["capacity"]
                results.append(item)
            return results, None

    def create_booking(self, payload: Dict[str, Any], idempotency_key: Optional[str] = None) -> Tuple[Optional[Dict[str, Any]], Optional[str], bool]:
        fingerprint = repr(sorted(payload.items()))
        with self.lock:
            if idempotency_key and idempotency_key in self.idempotency:
                previous_fingerprint, booking_id = self.idempotency[idempotency_key]
                if previous_fingerprint != fingerprint:
                    return None, "IDEMPOTENCY_KEY_REUSED", False
                return copy.deepcopy(self.bookings[booking_id]), None, True
            vehicle = self.vehicles.get(payload["vehicleId"])
            workshop = self.workshops.get(payload["workshopId"])
            slot = self.slots.get(payload["slotId"])
            if not vehicle:
                return None, "VEHICLE_NOT_FOUND", False
            if not workshop or not workshop["active"]:
                return None, "WORKSHOP_NOT_FOUND", False
            if not slot or slot["workshopId"] != workshop["id"] or not self._active_slot(slot):
                return None, "SLOT_UNAVAILABLE", False
            service_ids = payload["serviceIds"]
            if any(service_id not in self.services for service_id in service_ids):
                return None, "SERVICE_NOT_FOUND", False
            if slot["reservedCount"] >= slot["capacity"]:
                return None, "SLOT_UNAVAILABLE", False
            slot["reservedCount"] += 1
            booking_id = "BKG-" + uuid.uuid4().hex[:12].upper()
            booking = {
                "id": booking_id,
                "vehicleId": vehicle["id"],
                "workshopId": workshop["id"],
                "slotId": slot["id"],
                "serviceIds": list(service_ids),
                "customer": copy.deepcopy(payload["customer"]),
                "status": "CONFIRMED",
                "createdAt": datetime.now().isoformat(),
                "slotReserved": True,
                "statusHistory": [{"from": None, "to": "CONFIRMED", "at": datetime.now().isoformat()}],
            }
            self.bookings[booking_id] = booking
            if idempotency_key:
                self.idempotency[idempotency_key] = (fingerprint, booking_id)
            return copy.deepcopy(booking), None, False

    def get_booking(self, booking_id: str) -> Optional[Dict[str, Any]]:
        with self.lock:
            booking = self.bookings.get(booking_id)
            if not booking:
                return None
            result = copy.deepcopy(booking)
            result["vehicle"] = copy.deepcopy(self.vehicles[booking["vehicleId"]])
            result["workshop"] = copy.deepcopy(self.workshops[booking["workshopId"]])
            result["slot"] = copy.deepcopy(self.slots[booking["slotId"]])
            result["services"] = [self.get_service(service_id) for service_id in booking["serviceIds"]]
            return result

    def reschedule_booking(self, booking_id: str, slot_id: str) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
        with self.lock:
            booking = self.bookings.get(booking_id)
            if not booking:
                return None, "BOOKING_NOT_FOUND"
            if booking["status"] in {"CANCELLED", "SERVICE_COMPLETED", "VEHICLE_DELIVERED"}:
                return None, "BOOKING_NOT_RESCHEDULABLE"
            new_slot = self.slots.get(slot_id)
            if not new_slot or new_slot["workshopId"] != booking["workshopId"] or not self._active_slot(new_slot):
                return None, "SLOT_UNAVAILABLE"
            old_slot = self.slots[booking["slotId"]]
            if new_slot["id"] != old_slot["id"] and new_slot["reservedCount"] >= new_slot["capacity"]:
                return None, "SLOT_UNAVAILABLE"
            if new_slot["id"] != old_slot["id"]:
                if booking["slotReserved"]:
                    old_slot["reservedCount"] -= 1
                new_slot["reservedCount"] += 1
                booking["slotId"] = new_slot["id"]
                booking["slotReserved"] = True
            old_status = booking["status"]
            if old_status != "RESCHEDULED":
                booking["status"] = "RESCHEDULED"
                booking["statusHistory"].append({"from": old_status, "to": "RESCHEDULED", "at": datetime.now().isoformat()})
            return copy.deepcopy(booking), None

    def cancel_booking(self, booking_id: str) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
        with self.lock:
            booking = self.bookings.get(booking_id)
            if not booking:
                return None, "BOOKING_NOT_FOUND"
            if booking["status"] in {"SERVICE_COMPLETED", "VEHICLE_DELIVERED"}:
                return None, "BOOKING_NOT_CANCELLABLE"
            if booking["status"] == "CANCELLED":
                return copy.deepcopy(booking), None
            if booking["slotReserved"]:
                self.slots[booking["slotId"]]["reservedCount"] -= 1
                booking["slotReserved"] = False
            old_status = booking["status"]
            booking["status"] = "CANCELLED"
            booking["statusHistory"].append({"from": old_status, "to": "CANCELLED", "at": datetime.now().isoformat()})
            return copy.deepcopy(booking), None

    def create_estimate(self, booking_id: str, vehicle_id: str, service_ids: List[str]) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
        with self.lock:
            booking = self.bookings.get(booking_id)
            if not booking:
                return None, "BOOKING_NOT_FOUND"
            if vehicle_id not in self.vehicles:
                return None, "VEHICLE_NOT_FOUND"
            if booking["vehicleId"] != vehicle_id:
                return None, "ESTIMATE_VEHICLE_MISMATCH"
            if len(service_ids) != len(set(service_ids)) or set(service_ids) != set(booking["serviceIds"]):
                return None, "ESTIMATE_SERVICES_MISMATCH"
            items = []
            for service_id in service_ids:
                service = self.services.get(service_id)
                if not service:
                    return None, "SERVICE_NOT_FOUND"
                items.append(self._service_estimate_item(service))
            return self._new_estimate(booking, items), None

    def _service_estimate_item(self, service: Dict[str, Any]) -> Dict[str, Any]:
        return {
            "id": "ITM-" + uuid.uuid4().hex[:12].upper(),
            "itemType": "service",
            "sourceId": service["id"],
            "name": service["name"],
            "description": service["description"],
            "quantity": 1,
            "unitPrice": _money(service["base_price_cents"]),
            "lineTotal": _money(service["base_price_cents"]),
            "durationMinutes": service["durationMinutes"],
        }

    def _new_estimate(self, booking: Dict[str, Any], items: List[Dict[str, Any]]) -> Dict[str, Any]:
        estimate_id = "EST-" + uuid.uuid4().hex[:12].upper()
        estimate = {
            "id": estimate_id,
            "bookingId": booking["id"],
            "vehicleId": booking["vehicleId"],
            "items": items,
            "subtotal_cents": 0,
            "tax_cents": 0,
            "total_cents": 0,
            "approved_total_cents": None,
            "currency": "INR",
            "status": "AWAITING_APPROVAL",
            "finalDecision": False,
            "decisionHistory": [],
            "createdAt": datetime.now().isoformat(),
        }
        self._recalculate(estimate)
        self.estimates[estimate_id] = estimate
        return copy.deepcopy(self._public_estimate(estimate))

    def _recalculate(self, estimate: Dict[str, Any]) -> None:
        subtotal = sum(
            int((Decimal(str(item["unitPrice"])) * Decimal(item["quantity"]) * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
            for item in estimate["items"]
        )
        tax = int((Decimal(subtotal) * TAX_RATE).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
        estimate["subtotal_cents"] = subtotal
        estimate["tax_cents"] = tax
        estimate["total_cents"] = subtotal + tax

    def _public_estimate(self, estimate: Dict[str, Any]) -> Dict[str, Any]:
        result = copy.deepcopy(estimate)
        result["subtotal"] = _money(result.pop("subtotal_cents"))
        result["tax"] = _money(result.pop("tax_cents"))
        result["total"] = _money(result.pop("total_cents"))
        approved = result.pop("approved_total_cents")
        result["approvedTotal"] = _money(approved) if approved is not None else None
        return result

    def add_estimate_item(self, estimate_id: str, payload: Dict[str, Any]) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
        with self.lock:
            estimate = self.estimates.get(estimate_id)
            if not estimate:
                return None, "ESTIMATE_NOT_FOUND"
            if estimate["finalDecision"]:
                return None, "ESTIMATE_ALREADY_DECIDED"
            item_type = payload.get("itemType")
            catalog_item_id = payload.get("catalogItemId")
            if not isinstance(item_type, str) or item_type not in {"service", "inspection", "part", "labour"}:
                return None, "INVALID_ESTIMATE_ITEM"
            if not isinstance(catalog_item_id, str):
                return None, "INVALID_ESTIMATE_ITEM"
            if item_type == "service":
                catalog_item = self.services.get(catalog_item_id)
                if not catalog_item:
                    return None, "CATALOG_ITEM_NOT_FOUND"
                item = self._service_estimate_item(catalog_item)
            else:
                catalog_item = self.extra_catalog.get(catalog_item_id)
                if not catalog_item or catalog_item["itemType"] != item_type:
                    return None, "CATALOG_ITEM_NOT_FOUND"
                item = {
                    "id": "ITM-" + uuid.uuid4().hex[:12].upper(),
                    "itemType": item_type,
                    "sourceId": catalog_item_id,
                    "name": catalog_item["name"],
                    "description": catalog_item["description"],
                    "quantity": 1,
                    "unitPrice": _money(catalog_item["price_cents"]),
                    "lineTotal": _money(catalog_item["price_cents"]),
                    "durationMinutes": catalog_item["durationMinutes"],
                }
            if any(existing["sourceId"] == item["sourceId"] for existing in estimate["items"]):
                return None, "DUPLICATE_ESTIMATE_ITEM"
            if payload.get("reason"):
                item["reason"] = payload["reason"].strip()
            estimate["items"].append(item)
            self._recalculate(estimate)
            estimate["status"] = "REVISED_AWAITING_APPROVAL"
            return copy.deepcopy(self._public_estimate(estimate)), None

    def decide_estimate(self, estimate_id: str, payload: Dict[str, Any]) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
        with self.lock:
            estimate = self.estimates.get(estimate_id)
            if not estimate:
                return None, "ESTIMATE_NOT_FOUND"
            decision = payload["decision"]
            if estimate["finalDecision"]:
                return None, "ESTIMATE_ALREADY_DECIDED"
            item_ids = [item["id"] for item in estimate["items"]]
            approved_ids = payload.get("approvedItemIds", [])
            rejected_ids = payload.get("rejectedItemIds", [])
            if not isinstance(approved_ids, list) or not isinstance(rejected_ids, list):
                return None, "INVALID_ITEM_DECISION"
            if len(approved_ids) != len(set(approved_ids)) or len(rejected_ids) != len(set(rejected_ids)):
                return None, "INVALID_ITEM_DECISION"
            if (set(approved_ids) | set(rejected_ids)) - set(item_ids):
                return None, "UNKNOWN_ESTIMATE_ITEM"
            if set(approved_ids) & set(rejected_ids):
                return None, "INVALID_ITEM_DECISION"
            if decision == "PARTIALLY_APPROVED":
                if set(approved_ids) | set(rejected_ids) != set(item_ids):
                    return None, "INCOMPLETE_ITEM_DECISION"
                approved = set(approved_ids)
            elif decision == "APPROVED":
                approved = set(item_ids)
            elif decision == "REJECTED":
                approved = set()
            elif decision == "CALLBACK_REQUESTED":
                approved = set()
            else:
                return None, "INVALID_ESTIMATE_DECISION"
            approved_subtotal = sum(
                int((Decimal(str(item["unitPrice"])) * Decimal(item["quantity"]) * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
                for item in estimate["items"] if item["id"] in approved
            )
            approved_tax = int((Decimal(approved_subtotal) * TAX_RATE).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
            approved_total = approved_subtotal + approved_tax
            estimate["approved_total_cents"] = approved_total
            estimate["status"] = decision
            if decision != "CALLBACK_REQUESTED":
                estimate["finalDecision"] = True
            audit_record = {
                "id": "AUD-" + uuid.uuid4().hex[:12].upper(),
                "estimateId": estimate_id,
                "decision": decision,
                "approvedItemIds": sorted(approved),
                "rejectedItemIds": sorted(set(item_ids) - approved),
                "approvedTotal": _money(approved_total),
                "createdAt": datetime.now().isoformat(),
            }
            estimate["decisionHistory"].append(audit_record)
            self.audit_records.append(copy.deepcopy(audit_record))
            return copy.deepcopy(self._public_estimate(estimate)), None

    def transition_status(self, booking_id: str, new_status: str) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
        transitions = {
            "CONFIRMED": {"VEHICLE_RECEIVED"},
            "RESCHEDULED": {"VEHICLE_RECEIVED"},
            "VEHICLE_RECEIVED": {"INSPECTION_IN_PROGRESS"},
            "INSPECTION_IN_PROGRESS": {"AWAITING_APPROVAL"},
            "AWAITING_APPROVAL": {"WORK_IN_PROGRESS"},
            "WORK_IN_PROGRESS": {"SERVICE_COMPLETED"},
            "SERVICE_COMPLETED": {"VEHICLE_DELIVERED"},
        }
        with self.lock:
            booking = self.bookings.get(booking_id)
            if not booking:
                return None, "BOOKING_NOT_FOUND"
            if new_status not in transitions.get(booking["status"], set()):
                return None, "INVALID_STATUS_TRANSITION"
            if new_status == "WORK_IN_PROGRESS":
                approvals = [
                    estimate for estimate in self.estimates.values()
                    if estimate["bookingId"] == booking_id and estimate["status"] in {"APPROVED", "PARTIALLY_APPROVED"}
                    and estimate["approved_total_cents"] and estimate["approved_total_cents"] > 0
                ]
                if not approvals:
                    return None, "APPROVAL_REQUIRED"
            old_status = booking["status"]
            booking["status"] = new_status
            booking["statusHistory"].append({"from": old_status, "to": new_status, "at": datetime.now().isoformat()})
            self.audit_records.append({
                "id": "AUD-" + uuid.uuid4().hex[:12].upper(),
                "bookingId": booking_id,
                "event": "STATUS_TRANSITION",
                "from": old_status,
                "to": new_status,
                "createdAt": datetime.now().isoformat(),
            })
            return copy.deepcopy(booking), None

    def survey_eligibility(self, booking_id: str) -> Optional[Dict[str, Any]]:
        with self.lock:
            booking = self.bookings.get(booking_id)
            if not booking:
                return None
            return {
                "bookingId": booking_id,
                "eligible": booking["status"] in {"SERVICE_COMPLETED", "VEHICLE_DELIVERED"},
                "status": booking["status"],
            }


store = VehicleServiceStore()
