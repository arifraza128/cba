import re
import ipaddress
from urllib.parse import urlparse, unquote

import streamlit as st

st.set_page_config(page_title="Job Link Checker", page_icon="🔎", layout="centered")

st.title("🔎 Job Link Checker")
st.write("Check a job or internship URL for common warning signs.")

KNOWN_JOB_PLATFORMS = {
    "linkedin.com", "indeed.com", "naukri.com", "glassdoor.com",
    "wellfound.com", "foundit.in", "internshala.com", "monster.com",
    "careers.google.com", "jobs.microsoft.com"
}

SHORTENERS = {
    "bit.ly", "tinyurl.com", "t.co", "ow.ly", "is.gd",
    "buff.ly", "cutt.ly", "rb.gy", "shorturl.at"
}

SCAM_WORDS = {
    "registration-fee", "registration_fee", "pay-to-apply", "paytoapply",
    "processing-fee", "processing_fee", "training-fee", "training_fee",
    "guaranteed-job", "guaranteedjob", "earn-money-fast"
}

def base_domain(hostname):
    """Simple hostname normalization; no external public-suffix database used."""
    hostname = hostname.lower().strip(".")
    return hostname[4:] if hostname.startswith("www.") else hostname

def is_domain_or_subdomain(host, domain):
    return host == domain or host.endswith("." + domain)

def check_job_url(raw_url):
    findings = []
    score = 0

    value = raw_url.strip()
    if not value:
        return None, ["Enter a job link to check."], 0

    # Add scheme only when the user entered a bare domain/link.
    if not re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*://", value):
        value = "https://" + value

    try:
        parsed = urlparse(value)
        host = parsed.hostname
        if not host:
            raise ValueError("The URL does not contain a valid hostname.")
    except Exception:
        return None, ["This does not look like a valid URL."], 100

    host = base_domain(host)
    full_url = unquote(value).lower()

    if parsed.scheme.lower() != "https":
        score += 20
        findings.append("The link does not use HTTPS.")

    if parsed.username or parsed.password:
        score += 35
        findings.append("The URL contains username/password information before the domain.")

    try:
        ipaddress.ip_address(host)
        score += 25
        findings.append("The link uses an IP address instead of a recognizable domain.")
    except ValueError:
        pass

    if host in SHORTENERS:
        score += 25
        findings.append("The link uses a URL-shortening service, so the destination is hidden.")

    if "xn--" in host:
        score += 25
        findings.append("The domain contains encoded characters that can be used for look-alike domains.")

    if len(host) > 45 or host.count("-") >= 3:
        score += 10
        findings.append("The domain is unusually long or contains many hyphens.")

    for word in SCAM_WORDS:
        if word in full_url:
            score += 25
            findings.append(f"The URL contains a suspicious term: '{word.replace('-', ' ').replace('_', ' ')}'.")
            break

    trusted_platform = any(is_domain_or_subdomain(host, domain) for domain in KNOWN_JOB_PLATFORMS)
    if trusted_platform:
        findings.append("The domain matches a recognized job platform.")
    else:
        findings.append("The domain is not in this small job-platform allowlist; check the employer's official website.")

    score = min(score, 100)

    if score >= 50:
        verdict = "Potential Scam"
    elif score >= 25:
        verdict = "Suspicious"
    else:
        verdict = "Lower Risk"

    if not findings:
        findings.append("No common URL warning signs were detected.")

    return verdict, findings, score

url = st.text_input(
    "Paste job or internship link",
    placeholder="https://company.com/careers/job-id"
)

if st.button("Check Link", type="primary", use_container_width=True):
    verdict, findings, score = check_job_url(url)

    if verdict is None:
        st.warning(findings[0])
    else:
        if verdict == "Potential Scam":
            st.error(f"⚠️ {verdict} — Risk score: {score}/100")
        elif verdict == "Suspicious":
            st.warning(f"⚠️ {verdict} — Risk score: {score}/100")
        else:
            st.success(f"ℹ️ {verdict} — Risk score: {score}/100")

        st.subheader("What was checked")
        for item in findings:
            st.write("• " + item)

        st.caption(
            "This is a basic URL-based heuristic, not a guarantee. "
            "A scam can use a genuine job platform, and a legitimate employer may use an unfamiliar domain. "
            "Never pay application, interview, security, or training fees; verify the vacancy on the employer's official careers page."
        )
