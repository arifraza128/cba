"""Demo certification catalog and exam details.

IMPORTANT: Values in this file are assignment/demo data. Replace them with
current information from authorized certification-provider APIs before use.
"""

CERTIFICATIONS = {
    "AWS Solutions Architect Associate": {
        "provider": "AWS",
        "exam_code": "SAA-C03",
        "level": "Associate",
    },
    "AWS Cloud Practitioner": {
        "provider": "AWS",
        "exam_code": "CLF-C02",
        "level": "Foundational",
    },
    "Azure Administrator Associate": {
        "provider": "Microsoft",
        "exam_code": "AZ-104",
        "level": "Associate",
    },
}

# Fees and durations are illustrative values copied from the supplied case study.
# They are NOT guaranteed to be current provider prices or policies.
EXAM_DETAILS = {
    "SAA-C03": {
        "exam_name": "AWS Solutions Architect Associate",
        "duration_minutes": 130,
        "question_type": "Multiple Choice",
        "fee": 150,
        "currency": "USD",
        "data_source": "assignment_demo_data",
    },
    "AZ-104": {
        "exam_name": "Azure Administrator Associate",
        "duration_minutes": 100,
        "question_type": "Multiple Choice",
        "fee": 165,
        "currency": "USD",
        "data_source": "assignment_demo_data",
    },
}

VOUCHER_PROGRAMS = {
    "SAA-C03": {
        "available": True,
        "voucher_type": "Training Partner Voucher",
        "discount_percent": 0,
        "instructions": "Check with an authorized training or voucher provider.",
        "data_source": "assignment_demo_data",
    }
}

# This is a test voucher for the local demonstration only. Never use demo codes
# as real discounts and never generate or guess production voucher codes.
DEMO_VOUCHERS = {
    "DEMO2026": {
        "valid": True,
        "status": "Active",
        "expiry_date": "2027-03-31",
        "applicable_exam_codes": ["SAA-C03"],
        "redeemed": False,
    }
}

CERTIFICATION_ALIASES = {
    "aws solutions architect associate": "AWS Solutions Architect Associate",
    "solutions architect associate": "AWS Solutions Architect Associate",
    "aws saa": "AWS Solutions Architect Associate",
    "saa-c03": "AWS Solutions Architect Associate",
    "aws cloud practitioner": "AWS Cloud Practitioner",
    "cloud practitioner": "AWS Cloud Practitioner",
    "clf-c02": "AWS Cloud Practitioner",
    "azure administrator associate": "Azure Administrator Associate",
    "azure administrator": "Azure Administrator Associate",
    "az-104": "Azure Administrator Associate",
}
