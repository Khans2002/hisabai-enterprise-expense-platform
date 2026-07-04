import os
from datetime import datetime
from expense_agent.ocr import run_ocr
from expense_agent.rag import check_policy_compliance, retrieve_policy_context
from expense_agent.fraud import detect_fraud
from expense_agent.store import save_expense, get_expense, list_expenses
from expense_agent.notifications import notify_pending_review, notify_decision, NOTIF_LOG_FILE

def test_store_operations() -> None:
    """Tests saving, retrieving, and listing claims in the local store."""
    session_id = "test-session-123"
    expense_data = {
        "amount": 150.00,
        "submitter": "tester@company.com",
        "category": "travel",
        "description": "Flight to Chicago",
        "date": "2026-07-03"
    }
    
    # Save expense
    rec = save_expense(session_id, expense_data, "pending")
    assert rec["session_id"] == session_id
    assert rec["amount"] == 150.00
    assert rec["status"] == "pending"
    
    # Get expense
    retrieved = get_expense(session_id)
    assert retrieved is not None
    assert retrieved["amount"] == 150.00
    
    # List expenses
    all_exp = list_expenses()
    assert len(all_exp) > 0
    assert any(x["session_id"] == session_id for x in all_exp)

def test_rag_compliance_checks() -> None:
    """Tests policy RAG compliance and violation logic."""
    # Meals limit check ($50 limit)
    report = check_policy_compliance(45.0, "meals", "Lunch with client")
    assert report["compliant"] is True
    
    report2 = check_policy_compliance(75.0, "meals", "Dinner with client")
    assert report2["compliant"] is False
    assert any("exceeds the $50.00 daily limit" in v for v in report2["violations"])
    
    # Alcohol check
    report3 = check_policy_compliance(30.0, "meals", "Team drinks (beer)")
    assert report3["compliant"] is False
    assert any("Alcohol is strictly prohibited" in v for v in report3["violations"])

    # Hotel lodging check ($200 limit)
    report4 = check_policy_compliance(250.0, "travel", "Hotel night stay in Chicago")
    assert report4["compliant"] is False
    assert any("Hotel stay exceeds the $200.00" in v for v in report4["violations"])
    
    # Software limit check ($100 limit)
    report5 = check_policy_compliance(150.0, "software", "AI subscription")
    assert report5["compliant"] is False
    assert any("Software purchase exceeds the $100.00" in v for v in report5["violations"])

def test_fraud_detection_logic() -> None:
    """Tests fraud duplicates and suspicious patterns."""
    # Seed an expense in history for duplicate checking
    dup_session = "seed-session-1"
    expense_payload = {
        "amount": 250.00,
        "submitter": "fraud-tester@company.com",
        "category": "travel",
        "description": "Conference flight",
        "date": "2026-07-03"
    }
    save_expense(dup_session, expense_payload, "approved")
    
    # Check exact duplicate submission
    fraud_report = detect_fraud({
        "session_id": "new-session-2",
        "amount": 250.00,
        "submitter": "fraud-tester@company.com",
        "category": "travel",
        "description": "Conference flight",
        "date": "2026-07-03"
    })
    
    assert "DUPLICATE_CLAIM" in fraud_report["flags"]
    assert fraud_report["risk_level"] == "high"
    assert fraud_report["duplicate_details"]["session_id"] == dup_session

    # Check weekend and round amount detection
    fraud_report2 = detect_fraud({
        "session_id": "new-session-3",
        "amount": 500.00, # Round amount
        "submitter": "somebody@company.com",
        "category": "equipment",
        "description": "Monitor",
        "date": "2026-07-05" # Sunday
    })
    assert "ROUND_AMOUNT" in fraud_report2["flags"]
    assert "WEEKEND_SUBMISSION" in fraud_report2["flags"]
    assert fraud_report2["risk_score"] >= 35 # 20 (round) + 15 (weekend) = 35

def test_email_notifications_logging() -> None:
    """Tests that notifications successfully append mock summaries locally."""
    # Remove existing notifications log if present to make test robust
    if os.path.exists(NOTIF_LOG_FILE):
        os.remove(NOTIF_LOG_FILE)
        
    expense = {
        "amount": 350.00,
        "submitter": "alice@company.com",
        "category": "travel",
        "description": "Flight to Chicago",
        "date": "2026-07-03"
    }
    
    notify_pending_review(expense, "test-notif-session")
    notify_decision(expense, "approved", "Reimbursement is being processed.")
    
    assert os.path.exists(NOTIF_LOG_FILE)
    with open(NOTIF_LOG_FILE, "r", encoding="utf-8") as f:
        log_text = f.read()
        
    assert "TO: finance-manager@company.com" in log_text
    assert "SUBJECT: ACTION REQUIRED" in log_text
    assert "TO: alice@company.com" in log_text
    assert "Expense Claim APPROVED" in log_text
