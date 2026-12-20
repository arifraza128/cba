"""FastAPI application exposing the Certification Exam Assistant tools."""

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from dotenv import load_dotenv

load_dotenv()

from app.agent import process_message
from app.catalog import CERTIFICATIONS
from app.database import get_booking, init_db
from app.schemas import (
    BookingManagementRequest,
    BookingRequest,
    ChatRequest,
    VoucherValidationRequest,
)
from app.tools import (
    book_exam,
    check_voucher_availability,
    get_exam_code,
    get_exam_details,
    get_exam_slots,
    manage_exam_booking,
    validate_voucher,
)

init_db()
app = FastAPI(
    title="Intelligent Certification Exam Assistant",
    description=(
        "Assignment demo: certification lookup, voucher assistance, simulated scheduling, "
        "and local demo booking records. No live provider integration is configured."
    ),
    version="1.0.0",
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/")
def root():
    return {
        "message": "Certification Exam Assistant API is running.",
        "docs": "/docs",
        "demo_mode": True,
    }


@app.get("/health")
def health():
    return {"status": "ok", "demo_mode": True}


@app.get("/certifications")
def list_certifications():
    return {"data_source": "assignment_demo_data", "certifications": CERTIFICATIONS}


@app.get("/tools/exam-code")
def exam_code_lookup(certification_name: str = Query(..., min_length=1)):
    return get_exam_code(certification_name)


@app.get("/tools/exam-details")
def exam_details_lookup(exam_code: str = Query(..., min_length=1)):
    return get_exam_details(exam_code)


@app.get("/tools/vouchers")
def voucher_availability(exam_code: str = Query(...), provider: str = Query(...)):
    return check_voucher_availability(exam_code, provider)


@app.post("/tools/vouchers/validate")
def voucher_validation(payload: VoucherValidationRequest):
    return validate_voucher(payload.voucher_code, payload.exam_code)


@app.get("/tools/slots")
def schedule_lookup(
    exam_code: str = Query(...),
    exam_date: str = Query(..., description="YYYY-MM-DD"),
    exam_mode: str = Query(..., description="Online or Test Center"),
):
    return get_exam_slots(exam_code, exam_date, exam_mode)


@app.post("/bookings")
def create_demo_booking(payload: BookingRequest):
    result = book_exam(
        student_id=payload.student_id,
        exam_code=payload.exam_code,
        exam_date=payload.exam_date,
        exam_time=payload.exam_time,
        voucher_code=payload.voucher_code,
        exam_mode=payload.exam_mode,
        confirmed=payload.confirmed,
    )
    if result.get("status") == "failed":
        raise HTTPException(status_code=400, detail=result)
    return result


@app.get("/bookings/{booking_id}")
def booking_details(booking_id: str):
    booking = get_booking(booking_id)
    if not booking:
        raise HTTPException(status_code=404, detail="Booking ID not found in demo database.")
    return booking


@app.patch("/bookings/{booking_id}")
def update_demo_booking(booking_id: str, payload: BookingManagementRequest):
    result = manage_exam_booking(booking_id, payload.action, payload.new_date, payload.new_time)
    if result.get("status") in {"not_found", "error"}:
        raise HTTPException(status_code=400, detail=result)
    return result


@app.post("/chat")
def chat(payload: ChatRequest):
    return process_message(payload.session_id, payload.message)
