import datetime
import uuid

def lookup_policy(policy_id: str) -> dict:
    """
    Looks up policy details by policy_id.
    """
    if policy_id == "GL-2021-9947":
        # Compute expiry date as exactly today + 12 days
        expiry_date = (datetime.date.today() + datetime.timedelta(days=12)).isoformat()
        return {
            "policy_id": "GL-2021-9947",
            "holder_name": "BridgeCorp Holdings Inc.",
            "coverage_type": "General Liability",
            "status": "Active",
            "expiry_date": expiry_date,
            "coverage_limit_usd": 1500000,
            "additional_insured": False,
            "endorsements": [],
            "renewal_eligible": True,
            "account_manager": "james.ortega@insureco.com"
        }
    return {}

def check_compliance(request_type: str, policy_data: dict, stated_minimum: float = None) -> dict:
    """
    Runs plain conditional compliance checks based on request rules.
    """
    if not policy_data:
        return {
            "eligible": False,
            "flag_for_human": True,
            "blocking_issue": True,
            "issues": ["No policy data provided."]
        }
        
    status = policy_data.get("status")
    expiry_date_str = policy_data.get("expiry_date")
    coverage_limit = policy_data.get("coverage_limit_usd", 0)
    additional_insured = policy_data.get("additional_insured", False)
    
    if stated_minimum is None:
        stated_minimum = policy_data.get("stated_minimum")
        
    issues_detected = []
    flag_for_human = False
    blocking_issue = False
    
    # Check days to expiry
    days_to_expiry = None
    if expiry_date_str:
        try:
            expiry_date = datetime.date.fromisoformat(expiry_date_str)
            days_to_expiry = (expiry_date - datetime.date.today()).days
        except Exception:
            pass

    # Rule 1: Certificate Holder Update
    # Allowed automatically only if status == "Active" AND expiry_date is more than 30 days away.
    # Otherwise flag_for_human = True.
    if "cert_holder_update" in request_type or "update_certificate_holder" in request_type:
        if status != "Active":
            issues_detected.append(f"Policy status is not Active (current: {status}).")
            flag_for_human = True
        if days_to_expiry is None:
            issues_detected.append("Policy expiry date is missing or invalid.")
            flag_for_human = True
        elif days_to_expiry <= 30:
            issues_detected.append(f"Policy expires in {days_to_expiry} days (30 days or less remaining).")
            flag_for_human = True

    # Rule 2: Additional Insured Endorsement
    # Can be added if status == "Active". If the endorsement is not currently present, flag_for_human = True.
    # Cannot be added if status is "Expired".
    if "additional_insured" in request_type or "endorsement" in request_type:
        if status == "Expired":
            issues_detected.append("Cannot add additional insured endorsement because the policy is Expired.")
            blocking_issue = True
            flag_for_human = True
        elif status != "Active":
            issues_detected.append(f"Policy status is not Active (current: {status}).")
            flag_for_human = True
        elif not additional_insured:
            issues_detected.append("Additional insured endorsement is not currently present on the policy.")
            flag_for_human = True

    # Rule 3: Coverage Limit Check
    # If the requestor states a required minimum and coverage_limit_usd is below it,
    # return this as a blocking issue — must NOT auto-approve, must route to human review.
    if stated_minimum is not None:
        if coverage_limit < stated_minimum:
            issues_detected.append(
                f"Stated coverage minimum requirement of ${stated_minimum:,.2f} exceeds policy limit of ${coverage_limit:,.2f}."
            )
            blocking_issue = True
            flag_for_human = True

    return {
        "eligible": not blocking_issue and not flag_for_human,
        "flag_for_human": flag_for_human or blocking_issue,
        "blocking_issue": blocking_issue,
        "issues": issues_detected
    }

def create_ticket(summary: str, priority: str, flag_for_human: bool) -> dict:
    """
    Creates a mock ticket object.
    """
    ticket_id = f"TCK-{uuid.uuid4()}"
    return {
        "ticket_id": ticket_id,
        "summary": summary,
        "priority": priority,
        "flag_for_human": flag_for_human,
        "status": "Created"
    }

def send_reply(to: str, subject: str, body: str) -> dict:
    """
    Simulates sending an email reply.
    """
    return {
        "status": "sent",
        "to": to,
        "subject": subject,
        "body": body
    }
