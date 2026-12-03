import re
import streamlit as st

st.set_page_config(page_title="Job Scam Checker", page_icon="🛡️", layout="centered")

st.title("🛡️ Job Scam Checker")
st.write("Check job details for common recruitment scam warning signs.")

company = st.text_input("Company name", placeholder="Example: ABC Technologies")
company_email = st.text_input("Recruiter email", placeholder="hr@company.com")
salary = st.text_input("Salary offered", placeholder="Example: ₹25,000 per month")
job_description = st.text_area(
    "Paste job description / recruiter message",
    height=220,
    placeholder="Paste the job post, message, or offer details here..."
)

def analyze_job(company, email, salary, text):
    content = f"{company} {email} {salary} {text}".lower()
    score = 0
    warnings = []
    positive = []

    # Strong red flags
    strong_patterns = [
        (r"\b(registration|application|processing|security|training)\s*(fee|charge|payment)\b",
         35, "The recruiter mentions a registration, application, processing, security, or training fee."),
        (r"\b(pay|transfer|deposit|send)\b.{0,45}\b(money|fee|₹|rs\.?|inr|account)\b",
         35, "The message appears to ask you to send money."),
        (r"\b(otp|one.?time password|upi pin|cvv|atm pin)\b",
         45, "The message mentions highly sensitive information such as an OTP, UPI PIN, CVV, or ATM PIN."),
        (r"\b(guaranteed job|100% job|instant offer|no interview)\b",
         20, "The job promises guaranteed or instant selection without a normal hiring process."),
        (r"\b(whatsapp only|only on whatsapp|telegram only)\b",
         15, "Recruitment appears to be limited to WhatsApp or Telegram.")
    ]

    for pattern, points, message in strong_patterns:
        if re.search(pattern, content):
            score += points
            warnings.append(message)

    # Other suspicious signals
    if re.search(r"\b(no experience required|freshers)\b", content) and re.search(
        r"\b(₹|rs\.?|inr)\s?\d{2,3}\s?(lakh|lakhs|lpa)\b", content
    ):
        score += 15
        warnings.append("Very high salary may be advertised for an entry-level role; verify it independently.")

    if email.strip():
        domain = email.split("@")[-1].lower() if "@" in email else ""
        common_free_domains = {"gmail.com", "yahoo.com", "outlook.com", "hotmail.com", "rediffmail.com"}
        if domain in common_free_domains:
            score += 15
            warnings.append("Recruiter uses a free email provider rather than a company domain.")
        elif "@" in email and "." in domain:
            positive.append("Recruiter email uses a domain-style address; confirm it matches the company's official domain.")
        else:
            score += 10
            warnings.append("Recruiter email address appears incomplete or unusual.")
    else:
        warnings.append("No recruiter email was provided.")

    if not company.strip():
        score += 10
        warnings.append("Company name is missing.")

    if len(text.strip()) < 80:
        score += 5
        warnings.append("Very little job information was provided, so verification is limited.")

    if re.search(r"\b(bank details|account number|aadhaar|pan card|passport)\b", content):
        score += 15
        warnings.append("The message requests personal or financial information; share sensitive documents only through verified official processes.")

    score = min(score, 100)

    if score >= 50:
        verdict = "High Risk"
    elif score >= 25:
        verdict = "Needs Verification"
    else:
        verdict = "Fewer Warning Signs"

    if not warnings:
        warnings.append("No common scam phrases were detected in the information provided.")

    return verdict, score, warnings, positive

if st.button("Analyze Job Details", type="primary", use_container_width=True):
    if not job_description.strip() and not company.strip() and not company_email.strip():
        st.warning("Enter at least some job details to analyze.")
    else:
        verdict, score, warnings, positive = analyze_job(
            company, company_email, salary, job_description
        )

        if verdict == "High Risk":
            st.error(f"🚨 {verdict} — Risk score: {score}/100")
        elif verdict == "Needs Verification":
            st.warning(f"⚠️ {verdict} — Risk score: {score}/100")
        else:
            st.success(f"ℹ️ {verdict} — Risk score: {score}/100")

        st.subheader("Warning signs")
        for warning in warnings:
            st.write("• " + warning)

        if positive:
            st.subheader("Other indicators")
            for item in positive:
                st.write("• " + item)

        st.info(
            "This tool uses simple keyword rules. It cannot prove that a job is genuine or fraudulent. "
            "Verify the vacancy on the company's official careers website and never share OTPs, PINs, or money."
        )
