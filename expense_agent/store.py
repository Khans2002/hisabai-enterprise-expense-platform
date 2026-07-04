import os
import json
from datetime import datetime

STORE_FILE_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "artifacts",
    "expenses.json"
)

def _ensure_store_exists():
    """Initializes the database file and directory if they do not exist."""
    dir_name = os.path.dirname(STORE_FILE_PATH)
    if not os.path.exists(dir_name):
        os.makedirs(dir_name, exist_ok=True)
    if not os.path.exists(STORE_FILE_PATH):
        with open(STORE_FILE_PATH, "w", encoding="utf-8") as f:
            json.dump({}, f)

def load_all_expenses() -> dict:
    """Loads all records from the database, seeding demo data if missing."""
    _ensure_store_exists()
    try:
        with open(STORE_FILE_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
            if not data or "demo-session-travel-pending" not in data:
                data = seed_demo_data()
            return data
    except Exception:
        return {}

def seed_demo_data() -> dict:
    """Populates the database with realistic demo expense claims for HisabAI."""
    demo_expenses = {
        "demo-session-auto": {
            "session_id": "demo-session-auto",
            "amount": 45.00,
            "submitter": "bob@company.com",
            "category": "meals",
            "description": "Team lunch at Panera Bread",
            "date": "2026-06-18",
            "status": "approved",
            "ocr_data": {},
            "policy_report": {
                "compliant": True,
                "section": "meals",
                "policy_text": "The daily reimbursement limit for meals is $50.00 per person.",
                "violations": []
            },
            "fraud_report": {
                "flags": [],
                "risk_score": 0,
                "risk_level": "low",
                "duplicate_details": None
            },
            "created_at": "2026-06-18T12:00:00Z",
            "updated_at": "2026-06-18T12:05:00Z"
        },
        "demo-session-travel-pending": {
            "session_id": "demo-session-travel-pending",
            "amount": 850.00,
            "submitter": "alice@company.com",
            "category": "travel",
            "description": "Economy roundtrip ticket to San Francisco for the tech symposium.",
            "date": "2026-06-20",
            "status": "pending",
            "ocr_data": {
                "merchant": "United Airlines",
                "date": "2026-06-20",
                "description": "Roundtrip Flight NYC-SFO (Economy Class)",
                "amount": 850.00,
                "category": "travel"
            },
            "policy_report": {
                "compliant": True,
                "section": "travel",
                "policy_text": "All airline tickets must be booked in economy class. Travel-related expenses exceeding $1,000.00 require manager approval.",
                "violations": []
            },
            "fraud_report": {
                "flags": [],
                "risk_score": 0,
                "risk_level": "low",
                "duplicate_details": None
            },
            "created_at": "2026-06-20T09:15:00Z",
            "updated_at": "2026-06-20T09:16:00Z"
        },
        "demo-session-hotel-approved": {
            "session_id": "demo-session-hotel-approved",
            "amount": 240.00,
            "submitter": "charlie@company.com",
            "category": "travel",
            "description": "2 nights hotel stay for customer project alignment.",
            "date": "2026-06-22",
            "status": "approved",
            "ocr_data": {
                "merchant": "Hilton Hotels",
                "date": "2026-06-22",
                "description": "Room stay: 2 nights at Hilton Midtown NYC",
                "amount": 240.00,
                "category": "travel"
            },
            "policy_report": {
                "compliant": True,
                "section": "travel",
                "policy_text": "Lodging and hotel costs are capped at a maximum of $200.00 per night.",
                "violations": []
            },
            "fraud_report": {
                "flags": [],
                "risk_score": 0,
                "risk_level": "low",
                "duplicate_details": None
            },
            "created_at": "2026-06-22T10:30:00Z",
            "updated_at": "2026-06-23T14:20:00Z"
        },
        "demo-session-meal-rejected": {
            "session_id": "demo-session-meal-rejected",
            "amount": 180.00,
            "submitter": "dave@company.com",
            "category": "meals",
            "description": "Client celebration dinner at Steakhouse. Included premium wine selection.",
            "date": "2026-06-23",
            "status": "rejected",
            "ocr_data": {
                "merchant": "Steakhouse Prime",
                "date": "2026-06-23",
                "description": "1x Porterhouse Steak, 1x Premium Red Wine Bottle",
                "amount": 180.00,
                "category": "meals"
            },
            "policy_report": {
                "compliant": False,
                "section": "meals",
                "policy_text": "The daily reimbursement limit for meals is $50.00 per person. Submitting claims for alcohol is strictly prohibited.",
                "violations": [
                    "Meal expense exceeds the $50.00 daily limit per person.",
                    "Alcohol is strictly prohibited for reimbursement."
                ]
            },
            "fraud_report": {
                "flags": ["ROUND_AMOUNT"],
                "risk_score": 20,
                "risk_level": "low",
                "duplicate_details": None
            },
            "created_at": "2026-06-23T20:10:00Z",
            "updated_at": "2026-06-24T09:00:00Z"
        },
        "demo-session-duplicate-fraud": {
            "session_id": "demo-session-duplicate-fraud",
            "amount": 850.00,
            "submitter": "alice@company.com",
            "category": "travel",
            "description": "Economy roundtrip ticket to San Francisco for the tech symposium.",
            "date": "2026-06-20",
            "status": "pending",
            "ocr_data": {
                "merchant": "United Airlines",
                "date": "2026-06-20",
                "description": "Roundtrip Flight NYC-SFO (Economy Class)",
                "amount": 850.00,
                "category": "travel"
            },
            "policy_report": {
                "compliant": True,
                "section": "travel",
                "policy_text": "Submitting duplicate expense claims is strictly prohibited.",
                "violations": []
            },
            "fraud_report": {
                "flags": ["DUPLICATE_CLAIM"],
                "risk_score": 85,
                "risk_level": "high",
                "duplicate_details": {
                    "session_id": "demo-session-travel-pending",
                    "amount": 850.00,
                    "date": "2026-06-20",
                    "status": "pending"
                }
            },
            "created_at": "2026-07-03T14:00:00Z",
            "updated_at": "2026-07-03T14:00:00Z"
        },
        "demo-session-suspicious-medium": {
            "session_id": "demo-session-suspicious-medium",
            "amount": 1500.00,
            "submitter": "dave@company.com",
            "category": "equipment",
            "description": "Purchase of ergonomic standing desk and office setup. Submitted on Sunday.",
            "date": "2026-07-05",
            "status": "pending",
            "ocr_data": {
                "merchant": "Office Depot",
                "date": "2026-07-05",
                "description": "Workstation Standing Desk Pro",
                "amount": 1500.00,
                "category": "equipment"
            },
            "policy_report": {
                "compliant": False,
                "section": "equipment",
                "policy_text": "Reimbursement for home office equipment is limited to $500.00.",
                "violations": [
                    "Equipment purchase exceeds the $500.00 limit."
                ]
            },
            "fraud_report": {
                "flags": ["ROUND_AMOUNT", "WEEKEND_SUBMISSION", "MONTHLY_LIMIT_EXCEEDED"],
                "risk_score": 65,
                "risk_level": "medium",
                "duplicate_details": None
            },
            "created_at": "2026-07-05T11:00:00Z",
            "updated_at": "2026-07-05T11:00:00Z"
        }
    }
    # Merge with existing data if present
    try:
        with open(STORE_FILE_PATH, "r", encoding="utf-8") as f:
            existing_data = json.load(f)
    except Exception:
        existing_data = {}
    existing_data.update(demo_expenses)
    save_all_expenses(existing_data)
    return existing_data


def save_all_expenses(expenses: dict):
    """Saves all records to the database."""
    _ensure_store_exists()
    with open(STORE_FILE_PATH, "w", encoding="utf-8") as f:
        json.dump(expenses, f, indent=2)

def save_expense(
    session_id: str,
    expense_data: dict,
    status: str,
    ocr_data: dict = None,
    policy_report: dict = None,
    fraud_report: dict = None
) -> dict:
    """Creates or updates an expense record in the database."""
    expenses = load_all_expenses()
    
    # Preserve existing timestamps if updating
    created_at = datetime.utcnow().isoformat()
    if session_id in expenses:
        created_at = expenses[session_id].get("created_at", created_at)
        
    record = {
        "session_id": session_id,
        "amount": expense_data.get("amount", 0.0),
        "submitter": expense_data.get("submitter", "unknown"),
        "category": expense_data.get("category", "other"),
        "description": expense_data.get("description", ""),
        "date": expense_data.get("date", ""),
        "status": status,
        "ocr_data": ocr_data or {},
        "policy_report": policy_report or {},
        "fraud_report": fraud_report or {},
        "created_at": created_at,
        "updated_at": datetime.utcnow().isoformat()
    }
    
    expenses[session_id] = record
    save_all_expenses(expenses)
    return record

def get_expense(session_id: str) -> dict | None:
    """Retrieves a single expense by session ID."""
    expenses = load_all_expenses()
    return expenses.get(session_id)

def list_expenses() -> list[dict]:
    """Lists all expenses sorted by creation time (newest first)."""
    expenses = load_all_expenses()
    records = list(expenses.values())
    records.sort(key=lambda x: x.get("created_at", ""), reverse=True)
    return records

def update_status(session_id: str, status: str) -> dict | None:
    """Updates the status of an expense record."""
    expenses = load_all_expenses()
    if session_id in expenses:
        expenses[session_id]["status"] = status
        expenses[session_id]["updated_at"] = datetime.utcnow().isoformat()
        save_all_expenses(expenses)
        return expenses[session_id]
    return None
