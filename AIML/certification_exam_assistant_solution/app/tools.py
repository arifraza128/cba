"""The six business tools required by the case study.

All provider-facing operations are simulated. Replace demo dictionaries and
slot generation with authorized provider API clients for production use.
"""

from __future__ import annotations

from datetime import date, datetime, timezone
from typing import Any
from uuid import uuid4

from app.catalog import CERTIFICATIONS, DEMO_VOUCHERS, EXAM_DETAILS, VOUCHER_PROGRAMS
from app.database import create_booking, get_booking, update_booking_status


def get_exam_code(certification_name: str) -> dict[str, Any]:
    """Tool 1: Find the exam code for a certification name."""
    query = (certification_name or "").strip().casefold()
    for name, details in CERTIFICATIONS.items():
        if name.casefold() == query:
            return {"status": "success", "certification": name, **details}
    # Permit a direct exam-code lookup as a convenience.
    for name, details in CERTIFICATIONS.items():
        if details["exam_code"].casefold() == query:
            return {"status": "success", "certification": name, **details}
    return {
        "status": "not_found",
        "message": "Certification not found in the local demo catalog.",
        "available_certifications": list(CERTIFICATIONS.keys()),
    }


def get_exam_details(exam_code: str) -> dict[str, Any]:
    """Tool 2: Retrieve sample fee, duration, and question format."""
    details = EXAM_DETAILS.get((exam_code or "").strip().upper())
    if not details:
        return {
            "status": "not_found",
            "message": "Exam details are not available in the local demo catalog.",
        }
    return {"status": "success", "exam_code": exam_code.strip().upper(), **details}


def check_voucher_availability(exam_code: str, provider: str) -> dict[str, Any]:
    """Tool 3a: Check whether a demo voucher program is listed."""
    code = (exam_code or "").strip().upper()
    result = VOUCHER_PROGRAMS.get(code)
    if not result:
        return {
            "status": "success",
            "exam_code": code,
            "provider": provider,
            "available": False,
            "message": "No voucher program is listed in the local demo catalog.",
            "data_source": "assignment_demo_data",
        }
    return {"status": "success", "exam_code": code, "provider": provider, **result}


def validate_voucher(voucher_code: str, exam_code: str | None = None) -> dict[str, Any]:
    """Tool 3b: Validate a demo voucher's expiry, exam eligibility and redemption."""
    code = (voucher_code or "").strip().upper()
    voucher = DEMO_VOUCHERS.get(code)
    if not voucher:
        return {
            "valid": False,
            "status": "Not found",
            "message": "Voucher was not found in the demo voucher service.",
            "data_source": "demo_only",
        }

    expiry = date.fromisoformat(voucher["expiry_date"])
    today = date.today()
    if voucher.get("redeemed"):
        return {"valid": False, "status": "Already redeemed", "message": "This voucher has already been redeemed."}
    if today > expiry:
        return {"valid": False, "status": "Expired", "expiry_date": voucher["expiry_date"], "message": "This voucher has expired."}
    if exam_code and exam_code.strip().upper() not in voucher["applicable_exam_codes"]:
        return {
            "valid": False,
            "status": "Exam not eligible",
            "message": "This voucher is not applicable to the selected exam code.",
        }
    return {
        "valid": True,
        "status": "Active",
        "expiry_date": voucher["expiry_date"],
        "applicable_exam_codes": voucher["applicable_exam_codes"],
        "message": "Voucher is valid in the local demo service only.",
        "data_source": "demo_only",
    }


def get_exam_slots(exam_code: str, exam_date: str, exam_mode: str) -> dict[str, Any]:
    """Tool 4: Return simulated slots; this does not query a live provider."""
    code = (exam_code or "").strip().upper()
    if code not in {item["exam_code"] for item in CERTIFICATIONS.values()}:
        return {"status": "not_found", "message": "Unknown exam code."}
    try:
        requested_date = date.fromisoformat(exam_date)
    except (TypeError, ValueError):
        return {"status": "error", "message": "exam_date must use YYYY-MM-DD format."}
    if requested_date < date.today():
        return {"status": "error", "message": "The requested exam date is in the past."}
    mode = (exam_mode or "").strip().casefold()
    if mode not in {"online", "test center", "test-centre", "test centre"}:
        return {"status": "error", "message": "exam_mode must be Online or Test Center."}
    normalized_mode = "Online" if mode == "online" else "Test Center"
    return {
        "status": "success",
        "exam_code": code,
        "date": requested_date.isoformat(),
        "mode": normalized_mode,
        "slots": ["10:00 AM", "12:30 PM", "03:00 PM"],
        "source": "SIMULATED_DEMO_SLOTS",
        "warning": "These are sample slots only, not live provider availability.",
    }


def book_exam(
    student_id: str,
    exam_code: str,
    exam_date: str,
    exam_time: str,
    voucher_code: str = "",
    exam_mode: str = "Online",
    confirmed: bool = False,
) -> dict[str, Any]:
    """Tool 5: Create a local demo booking only after explicit confirmation."""
    if not confirmed:
        return {
            "status": "confirmation_required",
            "message": "Show the booking summary and obtain explicit student confirmation before booking.",
        }

    code = (exam_code or "").strip().upper()
    slot_result = get_exam_slots(code, exam_date, exam_mode)
    if slot_result.get("status") != "success":
        return {"status": "failed", "message": slot_result.get("message", "Unable to validate slot.")}
    if exam_time not in slot_result["slots"]:
        return {"status": "failed", "message": "Selected time is not in the simulated slot list."}

    voucher_result: dict[str, Any] | None = None
    if voucher_code:
        voucher_result = validate_voucher(voucher_code, code)
        if not voucher_result.get("valid"):
            return {"status": "failed", "message": "Invalid or ineligible voucher.", "voucher_result": voucher_result}

    booking_id = f"DEMO-{uuid4().hex[:8].upper()}"
    booking = {
        "booking_id": booking_id,
        "student_id": (student_id or "DEMO-STUDENT").strip(),
        "exam_code": code,
        "exam_date": exam_date,
        "exam_time": exam_time,
        "exam_mode": slot_result["mode"],
        "voucher_code": voucher_code.strip().upper() if voucher_code else None,
        "status": "DEMO_BOOKING_CREATED",
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    create_booking(booking)
    return {
        "status": "success",
        "booking_id": booking["booking_id"],
        "student_id": booking["student_id"],
        "exam_code": booking["exam_code"],
        "exam_date": booking["exam_date"],
        "exam_time": booking["exam_time"],
        "exam_mode": booking["exam_mode"],
        "voucher_code": booking["voucher_code"],
        "booking_status": booking["status"],
        "created_at": booking["created_at"],
        "provider_confirmation": False,
        "payment_processed": False,
        "message": "A local demo booking record was created. No real exam was booked and no payment was processed.",
    }


def manage_exam_booking(
    booking_id: str,
    action: str,
    new_date: str | None = None,
    new_time: str | None = None,
) -> dict[str, Any]:
    """Tool 6: Record a demo cancellation or reschedule request."""
    booking = get_booking((booking_id or "").strip())
    if not booking:
        return {"status": "not_found", "message": "Booking ID was not found in the local demo database."}

    normalized_action = (action or "").strip().casefold()
    if normalized_action == "cancel":
        update_booking_status(booking_id, "CANCELLATION_REQUESTED")
        return {
            "status": "cancellation_requested",
            "booking_id": booking_id,
            "message": "Cancellation request recorded in the demo database; no provider cancellation was submitted.",
        }
    if normalized_action == "reschedule":
        if not new_date or not new_time:
            return {"status": "error", "message": "new_date and new_time are required for a reschedule request."}
        slots = get_exam_slots(booking["exam_code"], new_date, booking["exam_mode"])
        if slots.get("status") != "success" or new_time not in slots.get("slots", []):
            return {"status": "error", "message": "The requested date/time is not available in the simulated slot list."}
        # Keep the existing booking details unchanged until a real provider
        # confirms the reschedule. Only record the request status in this demo.
        update_booking_status(booking_id, "RESCHEDULE_REQUESTED")
        return {
            "status": "reschedule_requested",
            "booking_id": booking_id,
            "new_date": new_date,
            "new_time": new_time,
            "message": "Reschedule request recorded locally; no provider reschedule was submitted.",
        }
    return {"status": "error", "message": "action must be 'reschedule' or 'cancel'."}
