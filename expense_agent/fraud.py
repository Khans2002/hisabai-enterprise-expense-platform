from datetime import datetime
from .store import list_expenses

def detect_fraud(new_expense: dict) -> dict:
    """Analyzes an expense for duplicate claims and suspicious patterns."""
    amount = float(new_expense.get("amount", 0.0))
    submitter = new_expense.get("submitter", "unknown")
    category = new_expense.get("category", "other")
    date_str = new_expense.get("date", "")
    description = new_expense.get("description", "")
    
    flags = []
    duplicate_details = None
    risk_score = 0
    
    # Load history
    history = list_expenses()
    
    # 1. Duplicate Claim Detection
    try:
        new_date = datetime.strptime(date_str, "%Y-%m-%d")
    except ValueError:
        new_date = None
        
    for old_exp in history:
        # Avoid matching against itself if this is an update
        if old_exp.get("session_id") == new_expense.get("session_id"):
            continue
            
        old_amount = float(old_exp.get("amount", 0.0))
        old_submitter = old_exp.get("submitter", "")
        old_date_str = old_exp.get("date", "")
        
        # Check identical description and amount
        desc_match = (
            description.strip().lower() == old_exp.get("description", "").strip().lower()
            and abs(amount - old_amount) < 0.01
            and submitter == old_submitter
        )
        
        # Check matching amount and date proximity (within 3 days)
        date_proximity = False
        if new_date and old_date_str:
            try:
                old_date = datetime.strptime(old_date_str, "%Y-%m-%d")
                days_diff = abs((new_date - old_date).days)
                if days_diff <= 3:
                    date_proximity = True
            except ValueError:
                pass
                
        amount_match = abs(amount - old_amount) < 0.01
        
        if desc_match or (amount_match and date_proximity and submitter == old_submitter and category == old_exp.get("category")):
            flags.append("DUPLICATE_CLAIM")
            duplicate_details = {
                "session_id": old_exp.get("session_id"),
                "amount": old_amount,
                "date": old_date_str,
                "status": old_exp.get("status")
            }
            risk_score += 80
            break  # Stop checking duplicates after first match

    # 2. Suspicious Patterns: Round Amounts
    # e.g., $100.00, $250.00, $1000.00
    if amount >= 100.0 and amount % 50.0 == 0:
        flags.append("ROUND_AMOUNT")
        risk_score += 20
        
    # 3. Weekend Submissions
    if new_date:
        if new_date.weekday() in (5, 6): # 5 = Saturday, 6 = Sunday
            flags.append("WEEKEND_SUBMISSION")
            risk_score += 15
            
    # 4. User Monthly Limit Exceeded
    # Sum up user's expenses in the same month
    if new_date:
        monthly_total = 0.0
        for exp in history:
            if exp.get("submitter") == submitter and exp.get("status") in ("approved", "pending"):
                exp_date_str = exp.get("date", "")
                if exp_date_str:
                    try:
                        exp_date = datetime.strptime(exp_date_str, "%Y-%m-%d")
                        if exp_date.year == new_date.year and exp_date.month == new_date.month:
                            monthly_total += float(exp.get("amount", 0.0))
                    except ValueError:
                        pass
                        
        if monthly_total + amount > 2000.0:
            flags.append("MONTHLY_LIMIT_EXCEEDED")
            risk_score += 30

    # Risk level categorization
    if risk_score >= 70:
        risk_level = "high"
    elif risk_score >= 30:
        risk_level = "medium"
    else:
        risk_level = "low"
        
    # Cap risk score at 100
    risk_score = min(risk_score, 100)
    
    return {
        "flags": flags,
        "risk_score": risk_score,
        "risk_level": risk_level,
        "duplicate_details": duplicate_details
    }
