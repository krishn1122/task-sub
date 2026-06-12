import os
from typing import TypedDict, List, Dict, Any, Optional
from langgraph.graph import StateGraph, END
from dotenv import load_dotenv

# Import mock tools
from tools import lookup_policy, check_compliance, create_ticket, send_reply

# Load environment variables
load_dotenv()

class AgentState(TypedDict):
    email_text: str
    parsed_intent: Dict[str, Any]
    policy_data: Dict[str, Any]
    compliance_results: Dict[str, Any]
    ticket_data: Optional[Dict[str, Any]]
    reply_data: Optional[Dict[str, Any]]
    issues_detected: List[str]
    tools_called: List[str]
    decision: Optional[str]      # "human_review", "auto_approved", "info_requested"
    reasoning_summary: str
    final_json: Optional[Dict[str, Any]]

def get_llm():
    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        return None
    try:
        from langchain_openai import ChatOpenAI
        return ChatOpenAI(
            model="gpt-4o-mini",
            api_key=api_key,
            temperature=0.0
        )
    except Exception as e:
        print(f"Warning: Failed to initialize ChatOpenAI: {e}")
        return None

def parse_email_with_llm(llm, email_text: str) -> dict:
    """
    Uses LLM to extract structured fields from the email text.
    """
    from langchain_core.prompts import ChatPromptTemplate
    from langchain_core.output_parsers import JsonOutputParser
    
    prompt = ChatPromptTemplate.from_messages([
        ("system", """You are an AI assistant designed to parse support emails for an insurance company.
Extract the following details from the email and format strictly as a JSON object:
- policy_id: Look for a policy number starting with GL or other letters (e.g. GL-2021-9947).
- requested_changes: List containing 'cert_holder_update' (if updating certificate holder) and/or 'additional_insured' (if adding additional insured endorsement).
- new_certificate_holder_name: Name of the new certificate holder (e.g. Bridgecorp Leasing LLC).
- new_certificate_holder_address: Address of the new certificate holder.
- stated_coverage_minimum: Stated required minimum coverage limit in USD as a number (e.g. 2000000 if $2M is requested). If none stated, return null.
- sender: The sender's email address.
- subject: The subject line of the email.

Response MUST be a valid JSON object matching these keys exactly."""),
        ("user", "{email_text}")
    ])
    
    chain = prompt | llm | JsonOutputParser()
    try:
        return chain.invoke({"email_text": email_text})
    except Exception as e:
        print(f"Error parsing email with LLM, falling back: {e}")
        return {}

def fallback_parse_email(email_text: str) -> dict:
    """
    Fallback regex parser when LLM/API key is not available.
    """
    import re
    res = {
        "policy_id": None,
        "requested_changes": [],
        "new_certificate_holder_name": None,
        "new_certificate_holder_address": None,
        "stated_coverage_minimum": None,
        "sender": "sarah.kim@bridgecorp.com",
        "subject": "Urgent – Certificate update needed"
    }
    
    # Parse policy ID
    policy_match = re.search(r"policy number is\s+(GL-\d{4}-\d{4})", email_text, re.IGNORECASE)
    if policy_match:
        res["policy_id"] = policy_match.group(1)
        
    # Check cert holder update
    if "certificate holder" in email_text.lower():
        res["requested_changes"].append("cert_holder_update")
        # Extract name and address if possible
        holder_match = re.search(
            r"new certificate holder should be:\s*\n*\s*(.+)\n\s*(.+)", 
            email_text, 
            re.IGNORECASE
        )
        if holder_match:
            res["new_certificate_holder_name"] = holder_match.group(1).strip()
            res["new_certificate_holder_address"] = holder_match.group(2).strip()
            
    # Check additional insured
    if "additional insured" in email_text.lower():
        res["requested_changes"].append("additional_insured")
        
    # Check stated minimum
    limit_match = re.search(r"\$(\d+)\s*M", email_text, re.IGNORECASE)
    if limit_match:
        res["stated_coverage_minimum"] = float(limit_match.group(1)) * 1000000
        
    return res

# --- Node Functions ---

def parse_email_node(state: AgentState) -> dict:
    email_text = state["email_text"]
    llm = get_llm()
    
    if llm:
        print("[Node: parse_email] Parsing email using OpenAI LLM...")
        parsed_intent = parse_email_with_llm(llm, email_text)
        # Ensure fallback values if parsing was incomplete
        if not parsed_intent.get("policy_id"):
            parsed_intent = fallback_parse_email(email_text)
    else:
        print("[Node: parse_email] No API Key found, parsing using fallback logic...")
        parsed_intent = fallback_parse_email(email_text)
        
    return {"parsed_intent": parsed_intent}

def lookup_policy_node(state: AgentState) -> dict:
    parsed_intent = state["parsed_intent"]
    policy_id = parsed_intent.get("policy_id")
    
    print(f"[Node: lookup_policy] Performing lookup for policy: {policy_id}")
    
    policy_data = {}
    if policy_id:
        policy_data = lookup_policy(policy_id)
        
    return {
        "policy_data": policy_data,
        "tools_called": state["tools_called"] + ["lookup_policy"]
    }

def check_compliance_node(state: AgentState) -> dict:
    parsed_intent = state["parsed_intent"]
    policy_data = state["policy_data"]
    
    # Map requested changes to format expected by tool
    requested_changes = parsed_intent.get("requested_changes", [])
    request_type = ",".join(requested_changes)
    stated_minimum = parsed_intent.get("stated_coverage_minimum")
    
    print(f"[Node: check_compliance] Running compliance checks for requests: {requested_changes}")
    
    compliance = check_compliance(request_type, policy_data, stated_minimum)
    
    return {
        "compliance_results": compliance,
        "tools_called": state["tools_called"] + ["check_compliance"]
    }

def decide_action_node(state: AgentState) -> dict:
    parsed_intent = state["parsed_intent"]
    compliance = state["compliance_results"]
    
    issues = list(compliance.get("issues", []))
    
    # 1. Handle ambiguity
    is_ambiguous = False
    ambiguity_reasons = []
    
    if not parsed_intent.get("policy_id"):
        is_ambiguous = True
        ambiguity_reasons.append("Missing policy identifier.")
    if "cert_holder_update" in parsed_intent.get("requested_changes", []) and not parsed_intent.get("new_certificate_holder_name"):
        is_ambiguous = True
        ambiguity_reasons.append("Missing new certificate holder name.")
        
    if is_ambiguous:
        decision = "info_requested"
        issues.extend(ambiguity_reasons)
        summary = "Refused to act due to ambiguous or missing information: " + " ".join(ambiguity_reasons)
        print(f"[Node: decide_action] Decision: {decision}. Reasons: {summary}")
        return {
            "decision": decision,
            "issues_detected": issues,
            "reasoning_summary": summary
        }
        
    # 2. Evaluate compliance issues
    if compliance.get("blocking_issue"):
        decision = "human_review"
        summary = "Blocked auto-approval due to compliance violation: " + "; ".join(compliance.get("issues", []))
    elif compliance.get("flag_for_human"):
        decision = "human_review"
        summary = "Flagged for human review due to compliance warning: " + "; ".join(compliance.get("issues", []))
    else:
        decision = "auto_approved"
        summary = "All compliance checks passed. Request automatically approved."
        
    print(f"[Node: decide_action] Decision: {decision}. Summary: {summary}")
    return {
        "decision": decision,
        "issues_detected": issues,
        "reasoning_summary": summary
    }

def create_ticket_node_step(state: AgentState) -> dict:
    policy_id = state["parsed_intent"].get("policy_id", "UNKNOWN")
    decision = state["decision"]
    
    print(f"[Node: create_ticket] Creating ticket for decision: {decision}")
    
    summary = f"Human review needed for Policy {policy_id} update request."
    priority = "High" if state["compliance_results"].get("blocking_issue") else "Medium"
    
    ticket = create_ticket(summary, priority, flag_for_human=True)
    
    return {
        "ticket_data": ticket,
        "tools_called": state["tools_called"] + ["create_ticket"]
    }

def send_reply_node_step(state: AgentState) -> dict:
    parsed_intent = state["parsed_intent"]
    decision = state["decision"]
    issues = state["issues_detected"]
    policy_data = state["policy_data"]
    
    to = parsed_intent.get("sender", "support@insureco.com")
    original_subject = parsed_intent.get("subject", "Certificate Update Request")
    subject = f"Re: {original_subject}"
    
    policy_id = parsed_intent.get("policy_id", "UNKNOWN")
    account_manager = policy_data.get("account_manager", "your account manager")
    
    print(f"[Node: send_reply] Sending confirmation/triage reply email to: {to}")
    
    # Constructing a dynamic email body
    if decision == "human_review":
        body = f"""Hi Sarah,

Thank you for contacting InsureCo Support. We have received your request to update the certificate holder and verify coverage limits for policy {policy_id}.

Due to policy rules and compliance standards, your request has been routed to human review. The following items require manual approval:
"""
        for issue in issues:
            body += f"- {issue}\n"
            
        body += f"\nWe have created ticket {state['ticket_data'].get('ticket_id', 'TCK-UNKNOWN')} for this request. Our team will review this shortly. If you have any urgent questions, please feel free to reach out to {account_manager}.\n\nBest regards,\nInsureCo Support"
        
    elif decision == "info_requested":
        body = f"""Hi Sarah,

Thank you for contacting InsureCo Support. We received your request, but require additional information before we can proceed:
"""
        for issue in issues:
            body += f"- {issue}\n"
            
        body += f"\nPlease reply to this email with the missing details so we can assist you.\n\nBest regards,\nInsureCo Support"
        
    else:  # auto_approved
        body = f"""Hi Sarah,

Thank you for contacting InsureCo Support. We are pleased to inform you that your request to update the certificate holder for policy {policy_id} has been automatically approved.

Your policy records have been successfully updated.

Best regards,\nInsureCo Support"""

    reply = send_reply(to, subject, body)
    
    return {
        "reply_data": reply,
        "tools_called": state["tools_called"] + ["send_reply"]
    }

def finalize_node(state: AgentState) -> dict:
    print("[Node: finalize] Compiling final structured JSON output...")
    
    ticket_id = state["ticket_data"].get("ticket_id") if state.get("ticket_data") else None
    reply_sent = state.get("reply_data") is not None
    
    final_json = {
        "decision": state["decision"],
        "ticket_id": ticket_id,
        "reply_sent": reply_sent,
        "issues_detected": state["issues_detected"],
        "tools_called": state["tools_called"],
        "reasoning_summary": state["reasoning_summary"]
    }
    
    return {"final_json": final_json}

# --- Routing Logic ---

def route_after_decision(state: AgentState) -> str:
    if state["decision"] == "human_review":
        return "create_ticket"
    return "send_reply"

# --- Graph Construction ---

def build_graph():
    builder = StateGraph(AgentState)
    
    # Register Nodes
    builder.add_node("parse_email", parse_email_node)
    builder.add_node("lookup_policy", lookup_policy_node)
    builder.add_node("check_compliance", check_compliance_node)
    builder.add_node("decide_action", decide_action_node)
    builder.add_node("create_ticket", create_ticket_node_step)
    builder.add_node("send_reply", send_reply_node_step)
    builder.add_node("finalize", finalize_node)
    
    # Establish Flow
    builder.set_entry_point("parse_email")
    
    builder.add_edge("parse_email", "lookup_policy")
    builder.add_edge("lookup_policy", "check_compliance")
    builder.add_edge("check_compliance", "decide_action")
    
    # Branching
    builder.add_conditional_edges(
        "decide_action",
        route_after_decision,
        {
            "create_ticket": "create_ticket",
            "send_reply": "send_reply"
        }
    )
    
    builder.add_edge("create_ticket", "send_reply")
    builder.add_edge("send_reply", "finalize")
    builder.add_edge("finalize", END)
    
    return builder.compile()
