"""Pydantic request and response models for the FastAPI service."""

from pydantic import BaseModel, Field


class VoucherValidationRequest(BaseModel):
    voucher_code: str = Field(min_length=1, max_length=80)
    exam_code: str | None = None


class BookingRequest(BaseModel):
    student_id: str = "DEMO-STUDENT"
    exam_code: str
    exam_date: str
    exam_time: str
    exam_mode: str = "Online"
    voucher_code: str = ""
    confirmed: bool = False


class BookingManagementRequest(BaseModel):
    action: str
    new_date: str | None = None
    new_time: str | None = None


class ChatRequest(BaseModel):
    session_id: str = Field(min_length=1, max_length=100)
    message: str = Field(min_length=1, max_length=4000)
