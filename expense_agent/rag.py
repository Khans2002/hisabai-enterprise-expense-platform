import os
import re

POLICY_FILE_PATH = os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    "policies",
    "company_policy.md"
)

def load_policy_sections() -> dict[str, str]:
    """Parses the company policy markdown into sections."""
    if not os.path.exists(POLICY_FILE_PATH):
        return {}
    
    with open(POLICY_FILE_PATH, "r", encoding="utf-8") as f:
        content = f.read()
    
    # Split by markdown headers
    sections = {}
    pattern = r"##\s+([^\n]+)\n(.*?)(?=\n##|$)"
    matches = re.findall(pattern, content, re.DOTALL)
    
    for title, text in matches:
        key = title.lower().replace("expense policy", "").strip()
        sections[key] = text.strip()
        
    return sections

def retrieve_policy_context(category: str, description: str) -> tuple[str, str]:
    """Retrieves the most relevant policy section and text.
    
    Returns a tuple of (section_name, policy_text).
    """
    sections = load_policy_sections()
    category_lower = category.lower()
    description_lower = description.lower()
    
    # Matching rules
    if "meal" in category_lower or "food" in category_lower or "restaurant" in description_lower or "lunch" in description_lower or "dinner" in description_lower:
        section = "meals"
    elif "travel" in category_lower or "flight" in category_lower or "hotel" in category_lower or "cab" in description_lower or "taxi" in description_lower or "stay" in description_lower:
        section = "travel"
    elif "equipment" in category_lower or "hardware" in category_lower or "desk" in description_lower or "monitor" in description_lower or "chair" in description_lower or "laptop" in description_lower:
        section = "equipment"
    elif "software" in category_lower or "hosting" in category_lower or "saas" in category_lower or "subscription" in description_lower or "cloud" in description_lower:
        section = "software"
    else:
        section = "general compliance and duplicates"
        
    policy_text = sections.get(section, "")
    # Always append the general compliance section for safety
    if section != "general compliance and duplicates" and "general compliance and duplicates" in sections:
        policy_text += "\n\nGeneral Rules:\n" + sections["general compliance and duplicates"]
        
    return section, policy_text

def check_policy_compliance(amount: float, category: str, description: str) -> dict:
    """Checks compliance of an expense against retrieved policy guidelines."""
    section_name, policy_text = retrieve_policy_context(category, description)
    violations = []
    category_lower = category.lower()
    description_lower = description.lower()
    
    # 1. Meals Check
    if section_name == "meals":
        if amount > 50.0:
            violations.append("Meal expense exceeds the $50.00 daily limit per person.")
        if "alcohol" in description_lower or "wine" in description_lower or "beer" in description_lower:
            violations.append("Alcohol is strictly prohibited for reimbursement.")
            
    # 2. Travel Check
    elif section_name == "travel":
        if "first class" in description_lower or "business class" in description_lower:
            violations.append("First/Business class flights are prohibited without pre-approval.")
        if "hotel" in description_lower or "stay" in description_lower or "lodging" in description_lower:
            # Check if hotel amount is high
            if amount > 200.0:
                violations.append("Hotel stay exceeds the $200.00 per night cap.")
        if amount > 1000.0:
            violations.append("Travel expense exceeds $1,000.00 and requires manager review.")
            
    # 3. Equipment Check
    elif section_name == "equipment":
        if amount > 500.0:
            violations.append("Equipment purchase exceeds the $500.00 limit.")
            
    # 4. Software Check
    elif section_name == "software":
        if amount > 100.0:
            violations.append("Software purchase exceeds the $100.00 limit and requires IT approval.")
            
    compliance = len(violations) == 0
    
    return {
        "compliant": compliance,
        "section": section_name,
        "policy_text": policy_text,
        "violations": violations
    }
