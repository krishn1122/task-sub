# Support Email Triage System (LangGraph Agent)

A LangGraph-based agentic system that triages incoming customer support emails, processes policy details, verifies compliance against policy rules, creates support tickets, and drafts notification replies.

## Demo Video

Here is a system demonstration of the agent triaging support requests:

https://github.com/krishn1122/task-sub/blob/static-setup/demo_video.mp4

Alternatively, you can watch it locally: [demo_video.mp4](demo_video.mp4)

<video src="demo_video.mp4" width="100%" controls></video>

## Setup & Running

This project runs inside a Python virtual environment (`.venv`).

### Prerequisites
- Python 3.10+ installed on the host system.

### Installation & Execution

1. **Create and Activate Virtual Environment** (already set up in workspace):
   ```bash
   python -m venv .venv
   # Windows:
   .venv\Scripts\activate
   # Linux/macOS:
   source .venv/bin/activate
   ```

2. **Install Dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

3. **Configure Environment Variables** (Optional):
   Create a `.env` file in the root directory and add your OpenAI API Key:
   ```env
   OPENAI_API_KEY=your_openai_api_key_here
   ```
   *Note: If no API key is set, the system automatically falls back to a highly robust regex-based parser, enabling execution and validation of the entire LangGraph workflow without requiring keys.*

4. **Run the Agent**:
   ```bash
   python main.py
   ```

---

## Architecture & Agent Design

The system is built as a stateful graph using **LangGraph**. The state tracking and node execution flow are structured as follows:

```mermaid
graph TD
    Start([Start]) --> parse_email[parse_email]
    parse_email --> lookup_policy[lookup_policy]
    lookup_policy --> check_compliance[check_compliance]
    check_compliance --> decide_action[decide_action]
    
    decide_action -->|decision = human_review| create_ticket[create_ticket]
    decide_action -->|decision != human_review| send_reply[send_reply]
    
    create_ticket --> send_reply
    send_reply --> finalize[finalize]
    finalize --> End([End])
```

### 1. Agent State Schema
Defines the context passed between nodes:
- `email_text` (str): Raw input email content.
- `parsed_intent` (dict): Email details (policy ID, requested changes, stated minimum).
- `policy_data` (dict): Internal policy record fetched dynamically.
- `compliance_results` (dict): Compliance checks output.
- `ticket_data` (dict): Support ticket metadata.
- `reply_data` (dict): Confirmation email metadata.
- `issues_detected` (list): Issues found.
- `tools_called` (list): Ordered trace of invoked tools.
- `decision` (str): `"human_review"`, `"auto_approved"`, or `"info_requested"`.
- `reasoning_summary` (str): Text explaining the decision pathway.

### 2. Node Explanations
- **`parse_email`**: Extracts metadata from the email (using the OpenAI LLM if configured; fallback regex otherwise).
- **`lookup_policy`**: Queries the policy database (`lookup_policy` mock tool) using the parsed policy ID.
- **`check_compliance`**: Runs conditional business rules to verify policy status, expiration dates, endorsements, and coverage limit requirements.
- **`decide_action`**: Evaluates compliance issues and maps them to a path (e.g. human review or auto-approval).
- **`create_ticket`**: Generates a support ticket (`create_ticket` mock tool) if flagged for human review.
- **`send_reply`**: Drafts and sends an email confirmation (`send_reply` mock tool) listing status and any issues detected.
- **`finalize`**: Formats the final state into the structured JSON schema.

---

## Sample Execution Output

Below is the execution log and JSON response produced by triaging Sarah Kim's support email:

### Execution Log Trace
```text
Initializing LangGraph Agent...
Invoking Agent Graph with sample support email...
--------------------------------------------------
[Node: parse_email] No API Key found, parsing using fallback logic...
[Node: lookup_policy] Performing lookup for policy: GL-2021-9947
[Node: check_compliance] Running compliance checks for requests: ['cert_holder_update', 'additional_insured']
[Node: decide_action] Decision: human_review. Summary: Blocked auto-approval due to compliance violation: Policy expires in 12 days (30 days or less remaining).; Additional insured endorsement is not currently present on the policy.; Stated coverage minimum requirement of $2,000,000.00 exceeds policy limit of $1,500,000.00.
[Node: create_ticket] Creating ticket for decision: human_review
[Node: send_reply] Sending confirmation/triage reply email to: sarah.kim@bridgecorp.com
[Node: finalize] Compiling final structured JSON output...
--------------------------------------------------

Agent Execution Completed successfully.
```

### Final JSON Response
```json
{
  "decision": "human_review",
  "ticket_id": "TCK-c415c530-48cb-4334-86be-a247660b71e8",
  "reply_sent": true,
  "issues_detected": [
    "Policy expires in 12 days (30 days or less remaining).",
    "Additional insured endorsement is not currently present on the policy.",
    "Stated coverage minimum requirement of $2,000,000.00 exceeds policy limit of $1,500,000.00."
  ],
  "tools_called": [
    "lookup_policy",
    "check_compliance",
    "create_ticket",
    "send_reply"
  ],
  "reasoning_summary": "Blocked auto-approval due to compliance violation: Policy expires in 12 days (30 days or less remaining).; Additional insured endorsement is not currently present on the policy.; Stated coverage minimum requirement of $2,000,000.00 exceeds policy limit of $1,500,000.00."
}
```

### Confirmation Reply Drafted
```text
To: sarah.kim@bridgecorp.com
Subject: Re: Urgent – Certificate update needed
------------------------------
Hi Sarah,

Thank you for contacting InsureCo Support. We have received your request to update the certificate holder and verify coverage limits for policy GL-2021-9947.

Due to policy rules and compliance standards, your request has been routed to human review. The following items require manual approval:
- Policy expires in 12 days (30 days or less remaining).
- Additional insured endorsement is not currently present on the policy.
- Stated coverage minimum requirement of $2,000,000.00 exceeds policy limit of $1,500,000.00.

We have created ticket TCK-c415c530-48cb-4334-86be-a247660b71e8 for this request. Our team will review this shortly. If you have any urgent questions, please feel free to reach out to james.ortega@insureco.com.

Best regards,
InsureCo Support
```

---

## Future Improvements & Design Decisions

Given more time, here are key enhancements we would implement:
1. **Interactive Human-in-the-Loop Node**: Integrate `interrupt_before` in LangGraph to pause the graph execution during compliance shortfalls, enabling a human reviewer to review the ticket and approve/reject directly from the CLI or an API endpoint before the confirmation email is drafted and sent.
2. **Multiple/Partial Policy Detection**: Enhance the LLM parsing to detect multiple policy identifiers inside single or threaded emails and loop over each policy sequentially or in parallel using LangGraph map-reduce capabilities.
3. **Database Integration**: Replace mock functions with real database access and external CRM ticket APIs (e.g. Jira or Zendesk).