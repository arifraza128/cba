"""Certification assistant with optional LangChain tool calling.

Without an API key, a local rule-based demo assistant is used. With an
OPENAI_API_KEY and the optional LangChain packages installed, GPT can call the
same business tools. Booking still requires an explicit confirmation flag.
"""

from __future__ import annotations

import json
import os
import re
from datetime import date, datetime
from typing import Any

from app.catalog import CERTIFICATION_ALIASES, CERTIFICATIONS
from app.database import load_conversation, save_conversation
from app.tools import (
    book_exam,
    check_voucher_availability,
    get_exam_code,
    get_exam_details,
    get_exam_slots,
    manage_exam_booking,
    validate_voucher,
)

SYSTEM_PROMPT = """You are a helpful Certification Exam Assistant.
Use the provided tools for catalog, fee, voucher, schedule and booking information.
Never invent certification codes, prices, voucher discounts, voucher validity, or exam slots.
Clearly say when information comes from demo data and not a live provider.
Before booking, summarize certification, exam code, date, time and mode, then wait for
an explicit yes/confirm from the student. Do not call the booking tool before that consent.
Reschedule and cancellation tools only create demo requests; never say a provider confirmed them.
Do not claim a real exam is booked unless an authorized provider confirms it.
"""


def _normalize_certification(message: str) -> str | None:
    text = message.casefold()
    for alias, canonical in CERTIFICATION_ALIASES.items():
        if alias in text:
            return canonical
    return None


def _extract_date(message: str) -> str | None:
    text = message.strip()
    candidates = [
        (r"\b\d{4}-\d{2}-\d{2}\b", "%Y-%m-%d"),
        (r"\b\d{1,2}\s+[A-Za-z]+\s+\d{4}\b", "%d %B %Y"),
        (r"\b\d{1,2}\s+[A-Za-z]{3}\s+\d{4}\b", "%d %b %Y"),
        (r"\b\d{1,2}-\d{1,2}-\d{4}\b", "%d-%m-%Y"),
    ]
    for pattern, date_format in candidates:
        match = re.search(pattern, text)
        if match:
            try:
                return datetime.strptime(match.group(0), date_format).date().isoformat()
            except ValueError:
                return None
    return None


def _extract_time(message: str) -> str | None:
    text = message.upper().replace(".", "")
    patterns = [
        (r"\b10(?::00)?\s*AM\b", "10:00 AM"),
        (r"\b12(?::30)?\s*PM\b", "12:30 PM"),
        (r"\b3(?::00)?\s*PM\b", "03:00 PM"),
        (r"\b15:00\b", "03:00 PM"),
        (r"\b12:30\b", "12:30 PM"),
        (r"\b10:00\b", "10:00 AM"),
    ]
    for pattern, value in patterns:
        if re.search(pattern, text):
            return value
    return None


def _langchain_reply(message: str, history: list[dict[str, str]]) -> str | None:
    """Run one GPT tool-calling turn when optional dependencies are available."""
    if not os.getenv("OPENAI_API_KEY"):
        return None
    try:
        from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage
        from langchain_core.tools import tool
        from langchain_openai import ChatOpenAI

        @tool
        def exam_code_lookup(certification_name: str) -> dict:
            """Find the exam code for a certification name."""
            return get_exam_code(certification_name)

        @tool
        def exam_fee_lookup(exam_code: str) -> dict:
            """Find sample exam fee, duration and question format."""
            return get_exam_details(exam_code)

        @tool
        def voucher_lookup(exam_code: str, provider: str) -> dict:
            """Check demo voucher program availability."""
            return check_voucher_availability(exam_code, provider)

        @tool
        def voucher_validation(voucher_code: str, exam_code: str = "") -> dict:
            """Validate a voucher in the local demo voucher service."""
            return validate_voucher(voucher_code, exam_code or None)

        @tool
        def exam_schedule(exam_code: str, exam_date: str, exam_mode: str) -> dict:
            """Get simulated exam slots for a date and mode."""
            return get_exam_slots(exam_code, exam_date, exam_mode)

        @tool
        def book_certification_exam(
            student_id: str,
            exam_code: str,
            exam_date: str,
            exam_time: str,
            voucher_code: str = "",
            exam_mode: str = "Online",
            confirmed: bool = False,
        ) -> dict:
            """Create a local demo booking only when confirmed is true."""
            return book_exam(student_id, exam_code, exam_date, exam_time, voucher_code, exam_mode, confirmed)

        @tool
        def manage_booking(
            booking_id: str,
            action: str,
            new_date: str = "",
            new_time: str = "",
        ) -> dict:
            """Create a demo reschedule or cancellation request."""
            return manage_exam_booking(booking_id, action, new_date or None, new_time or None)

        tools = [
            exam_code_lookup,
            exam_fee_lookup,
            voucher_lookup,
            voucher_validation,
            exam_schedule,
            book_certification_exam,
            manage_booking,
        ]
        tools_by_name = {item.name: item for item in tools}
        model = ChatOpenAI(
            model=os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
            temperature=0,
        ).bind_tools(tools)
        messages = [SystemMessage(content=SYSTEM_PROMPT)]
        for item in history[-12:]:
            if item.get("role") == "user":
                messages.append(HumanMessage(content=item.get("content", "")))
            elif item.get("role") == "assistant":
                messages.append(AIMessage(content=item.get("content", "")))
        messages.append(HumanMessage(content=message))

        for _ in range(4):
            response = model.invoke(messages)
            messages.append(response)
            calls = getattr(response, "tool_calls", []) or []
            if not calls:
                content = response.content
                if isinstance(content, list):
                    return "\n".join(str(part.get("text", part)) if isinstance(part, dict) else str(part) for part in content)
                return str(content)
            for call in calls:
                tool_obj = tools_by_name.get(call.get("name"))
                if tool_obj is None:
                    result = {"status": "error", "message": "Unknown tool."}
                else:
                    try:
                        result = tool_obj.invoke(call.get("args", {}))
                    except Exception as exc:  # Surface a safe tool failure, not a traceback.
                        result = {"status": "error", "message": f"Tool execution failed: {exc}"}
                messages.append(ToolMessage(content=json.dumps(result, default=str), tool_call_id=call["id"]))
        return "I could not complete that request in one conversation turn. Please break it into a smaller step."
    except ImportError:
        return None
    except Exception:
        # Keep the local demo usable even if an optional LLM connection fails.
        return None


def _rule_based_reply(message: str, context: dict[str, Any]) -> tuple[str, dict[str, Any]]:
    text = message.strip()
    lower = text.casefold()

    # A pending booking requires a clear yes/confirm before the booking tool runs.
    pending = context.get("pending_booking")
    decision = re.sub(r"[^a-z\s]", "", lower).strip()
    if pending and decision in {"yes", "yes confirm", "confirm", "confirmed", "proceed", "book it"}:
        result = book_exam(
            student_id=pending.get("student_id", "DEMO-STUDENT"),
            exam_code=pending["exam_code"],
            exam_date=pending["exam_date"],
            exam_time=pending["exam_time"],
            voucher_code=pending.get("voucher_code", ""),
            exam_mode=pending["exam_mode"],
            confirmed=True,
        )
        context.pop("pending_booking", None)
        return (
            f"Demo booking result: {json.dumps(result, indent=2)}\n\n"
            "Reminder: this only creates a local demo record; it does not book with an exam provider.",
            context,
        )
    if pending and decision in {"no", "cancel", "dont book", "do not book"}:
        context.pop("pending_booking", None)
        return "No booking was created. The pending booking summary has been cleared.", context

    # Reschedule/cancel existing demo booking.
    booking_match = re.search(r"DEMO-[A-Z0-9]{8}", text.upper())
    if booking_match and ("cancel" in lower or "reschedule" in lower):
        action = "cancel" if "cancel" in lower else "reschedule"
        new_date = _extract_date(text)
        new_time = _extract_time(text)
        result = manage_exam_booking(booking_match.group(0), action, new_date, new_time)
        return f"{json.dumps(result, indent=2)}\n\nThis is a local demo request only.", context

    certification = _normalize_certification(text)
    if certification:
        lookup = get_exam_code(certification)
        if lookup.get("status") == "success":
            context["exam_code"] = lookup["exam_code"]
            context["certification"] = certification

    # Voucher validation: recognize the supplied sample code or common code-like input.
    voucher_match = re.search(
        r"\bvoucher(?:\s+code)?\s*(?:is\s*)?([A-Z0-9-]{5,30})\b",
        text,
        flags=re.IGNORECASE,
    )
    if not voucher_match:
        voucher_match = re.search(r"\bDEMO2026\b", text, flags=re.IGNORECASE)
    if voucher_match and any(word in lower for word in ("valid", "check", "validate")):
        code = voucher_match.group(1) if voucher_match.lastindex else voucher_match.group(0)
        code = code.upper()
        result = validate_voucher(code, context.get("exam_code"))
        if result.get("valid"):
            context["voucher_code"] = code
        return f"Voucher validation result (demo only): {json.dumps(result, indent=2)}", context

    if any(word in lower for word in ("exam code", "code for", "code of")) and context.get("certification"):
        result = get_exam_code(context["certification"])
        return f"Exam code lookup: {json.dumps(result, indent=2)}", context

    if any(word in lower for word in ("fee", "cost", "duration", "how long", "question format")):
        code = context.get("exam_code")
        if not code:
            return "Which certification are you asking about? Please mention AWS Solutions Architect Associate, AWS Cloud Practitioner, or Azure Administrator Associate.", context
        result = get_exam_details(code)
        return f"Exam details (illustrative assignment data, not a current price quote): {json.dumps(result, indent=2)}", context

    if "voucher" in lower and any(word in lower for word in ("available", "discount", "need", "purchase", "buy", "option")):
        code = context.get("exam_code")
        if not code:
            return "Please tell me the certification or exam code first so I can check the demo voucher catalog.", context
        provider = next((v["provider"] for v in CERTIFICATIONS.values() if v["exam_code"] == code), "Unknown")
        result = check_voucher_availability(code, provider)
        return f"Voucher options (demo catalog only): {json.dumps(result, indent=2)}", context

    if any(word in lower for word in ("schedule", "slot", "available date", "book exam", "book my exam")):
        code = context.get("exam_code")
        if not code:
            return "Which certification exam would you like to schedule? Please provide its name first.", context
        requested_date = _extract_date(text)
        mode = "Online" if "online" in lower else ("Test Center" if "test center" in lower or "test centre" in lower else None)
        if not requested_date:
            return "What date would you prefer? Please use YYYY-MM-DD or a date such as 22 December 2026.", context
        if not mode:
            return "Would you prefer an Online exam or a Test Center exam?", context
        result = get_exam_slots(code, requested_date, mode)
        if result.get("status") == "success":
            context["last_slots"] = result
            context["preferred_date"] = requested_date
            context["exam_mode"] = mode
        return f"Schedule lookup (simulated slots, not live availability): {json.dumps(result, indent=2)}", context

    selected_time = _extract_time(text)
    if selected_time and context.get("last_slots"):
        slots = context["last_slots"].get("slots", [])
        if selected_time not in slots:
            return f"That time is not in the simulated slot list. Available demo times: {', '.join(slots)}.", context
        context["pending_booking"] = {
            "student_id": "DEMO-STUDENT",
            "exam_code": context["exam_code"],
            "exam_date": context["preferred_date"],
            "exam_time": selected_time,
            "exam_mode": context["exam_mode"],
            "voucher_code": context.get("voucher_code", ""),
        }
        pending = context["pending_booking"]
        return (
            "Please review this demo booking summary:\n"
            f"- Certification: {context.get('certification', pending['exam_code'])}\n"
            f"- Exam code: {pending['exam_code']}\n"
            f"- Date: {pending['exam_date']}\n"
            f"- Time: {pending['exam_time']}\n"
            f"- Mode: {pending['exam_mode']}\n\n"
            "Reply **confirm** to create a local demo booking record, or **no** to stop. "
            "No real exam will be booked.",
            context,
        )

    if certification:
        result = get_exam_code(certification)
        return (
            f"I found the certification in the demo catalog. Exam code: {result.get('exam_code')}. "
            "Would you like the sample fee/duration details, voucher options, or help checking a schedule?",
            context,
        )

    if "help" in lower or "hello" in lower or "hi" == lower:
        return (
            "Hello! I can help with certification exam codes, sample fees and duration, demo voucher validation, "
            "simulated exam slots, and local demo booking requests. Try: 'What is the exam code for AWS Solutions Architect Associate?' "
            "or 'Check slots for SAA-C03 on 2026-12-22 online'.",
            context,
        )

    return (
        "I can help with AWS, Azure, and the demo certification catalog. Please include the certification name or exam code, "
        "and tell me whether you need the exam code, fee/duration, voucher, schedule, or booking assistance.",
        context,
    )


def process_message(session_id: str, message: str) -> dict[str, Any]:
    history, context = load_conversation(session_id)
    llm_reply = _langchain_reply(message, history)
    if llm_reply is not None:
        reply = llm_reply
        used_llm = True
    else:
        reply, context = _rule_based_reply(message, context)
        used_llm = False

    history.append({"role": "user", "content": message})
    history.append({"role": "assistant", "content": reply})
    save_conversation(session_id, history, context)
    return {"session_id": session_id, "reply": reply, "used_llm": used_llm}
