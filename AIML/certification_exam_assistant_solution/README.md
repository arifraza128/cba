# Intelligent Certification Exam Assistant

A beginner-friendly Python solution for the supplied case study: **Intelligent Certification Exam Enquiry, Voucher Assistance & Exam Booking Agent**.

The project includes all six required business tools, a FastAPI backend, SQLite persistence, a simple Streamlit chatbot, conversation memory, and an optional LangChain + GPT tool-calling integration.

> **Demo / safety notice:** The local catalog, fees, voucher, and exam slots are sample data. Booking, cancellation, and rescheduling create local demo records or requests only. This project does not connect to AWS, Microsoft, Pearson VUE, PSI, a payment gateway, or any live examination provider. Do not use it to make real bookings or payments.

## 1. Project structure

```text
certification_exam_assistant_solution/
├── app/
│   ├── __init__.py
│   ├── agent.py          # Chat agent, memory, optional LangChain/GPT tool calling
│   ├── catalog.py        # Demo certifications, fee data and sample voucher
│   ├── database.py       # SQLite bookings and conversation memory
│   ├── main.py           # FastAPI REST API
│   ├── schemas.py        # API request models
│   └── tools.py          # Six required business tools
├── data/                 # SQLite database is created here on first run
├── frontend/
│   └── streamlit_app.py  # Student chatbot UI
├── tests/
│   └── test_tools.py
├── .env.example
├── .gitignore
├── requirements.txt
├── run_api.bat
└── run_frontend.bat
```

## 2. Requirements

- Python 3.10 or newer
- Internet connection only to install Python packages
- Optional: an OpenAI API key and LangChain packages for GPT tool calling

## 3. Setup on Windows (PowerShell)

Open PowerShell in this project folder and run:

```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

If PowerShell blocks virtual-environment activation, run this once in the current terminal:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.venv\Scripts\Activate.ps1
```

## 4. Start the backend

```powershell
python -m uvicorn app.main:app --reload
```

Open the interactive API documentation:

- http://127.0.0.1:8000/docs
- Health check: http://127.0.0.1:8000/health

Or double-click `run_api.bat` after installing the requirements.

## 5. Start the chatbot frontend

Keep the backend running. Open a second PowerShell window in the project folder, activate the same virtual environment, and run:

```powershell
python -m streamlit run frontend/streamlit_app.py
```

The browser will open the Streamlit chatbot. Alternatively, double-click `run_frontend.bat`.

## 6. Try these sample questions

1. `I want to take AWS Solutions Architect Associate. What is the exam code?`
2. `What is the fee and duration?`
3. `Do you have a voucher for this exam?`
4. `Please validate voucher DEMO2026 for SAA-C03.`
5. `Check online slots for 2026-12-22.`
6. `Select 10 AM.`
7. `Confirm.`

The assistant shows a booking summary and waits for confirmation before creating a demo booking record. The generated ID begins with `DEMO-`.

For a complete sequence, first identify the certification so the assistant remembers its exam code. The sample date must be today or a future date on your computer.

## 7. API endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/certifications` | List demo certification catalog |
| GET | `/tools/exam-code?certification_name=AWS%20Solutions%20Architect%20Associate` | Tool 1: exam code lookup |
| GET | `/tools/exam-details?exam_code=SAA-C03` | Tool 2: exam details and sample fee |
| GET | `/tools/vouchers?exam_code=SAA-C03&provider=AWS` | Tool 3: voucher availability |
| POST | `/tools/vouchers/validate` | Tool 3: voucher validation |
| GET | `/tools/slots?exam_code=SAA-C03&exam_date=2026-12-22&exam_mode=Online` | Tool 4: simulated slot lookup |
| POST | `/bookings` | Tool 5: create a local demo booking after confirmation |
| GET | `/bookings/{booking_id}` | Retrieve a local demo booking |
| PATCH | `/bookings/{booking_id}` | Tool 6: record a demo reschedule/cancel request |
| POST | `/chat` | Send a message to the assistant |

Example voucher-validation request body:

```json
{
  "voucher_code": "DEMO2026",
  "exam_code": "SAA-C03"
}
```

Example booking request body (the `confirmed` flag must be `true`):

```json
{
  "student_id": "STUDENT-001",
  "exam_code": "SAA-C03",
  "exam_date": "2026-12-22",
  "exam_time": "10:00 AM",
  "exam_mode": "Online",
  "voucher_code": "DEMO2026",
  "confirmed": true
}
```

## 8. Optional GPT + LangChain integration

The project works without an API key using the local rule-based assistant. To enable GPT tool calling:

1. Install the optional packages:

   ```powershell
   pip install "langchain>=0.2,<2.0" "langchain-openai>=0.1,<2.0"
   ```

2. Copy `.env.example` to `.env` and set your key:

   ```text
   OPENAI_API_KEY=your_api_key_here
   OPENAI_MODEL=gpt-4o-mini
   ```

3. Restart FastAPI. The application loads `.env` automatically and will use LangChain tool calling when the key and packages are available; otherwise it falls back to the local demo assistant.

Never commit `.env` or expose your API key in GitHub.

## 9. Run tests

```powershell
python -m pytest -q
```

## 10. How the assignment requirements are covered

| Assignment requirement | Implementation |
|---|---|
| Certification database | `app/catalog.py` |
| Tool 1: exam code lookup | `get_exam_code()` |
| Tool 2: exam details and fee | `get_exam_details()` |
| Tool 3: voucher help | `check_voucher_availability()` and `validate_voucher()` |
| Tool 4: schedule availability | `get_exam_slots()` |
| Tool 5: book examination | `book_exam()`; confirmation required |
| Tool 6: reschedule or cancel | `manage_exam_booking()` |
| LLM tool calling | Optional LangChain integration in `app/agent.py` |
| Conversation memory | SQLite `conversations` table |
| FastAPI | `app/main.py` |
| Student chatbot | `frontend/streamlit_app.py` |
| Human approval | Booking summary and explicit confirmation step |

## 11. Before production deployment

Replace the demo catalog, voucher dictionary, and sample slots with authenticated provider APIs. Add provider-specific identity checks, payment handling, cancellation/rescheduling policy checks, secure secret storage, authorization, audit logging, rate limiting, and provider-confirmed booking references. A real booking must only be reported as successful after the examination provider confirms it.
