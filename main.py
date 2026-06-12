import json
from agent import build_graph

# Input email string as specified by instructions
EMAIL_TEXT = """From: sarah.kim@bridgecorp.com
To: support@insureco.com
Date: Monday, 2 June 2026, 09:14 AM
Subject: Urgent – Certificate update needed

Hi,

I need to update the certificate holder on our general liability policy. The new certificate holder should be:

Bridgecorp Leasing LLC
4410 Industrial Blvd, Suite 200, Austin TX 78744

We also need the additional insured endorsement added if it's not already there. Our policy number is GL-2021-9947. Can you also check whether our coverage limit still meets the $2M requirement? We're up for renewal soon and want to make sure everything is in order.

Thanks,
Sarah Kim
Risk Manager, BridgeCorp Holdings"""

def main():
    print("Initializing LangGraph Agent...")
    # Compile graph
    graph = build_graph()
    
    # Initialize state
    initial_state = {
        "email_text": EMAIL_TEXT,
        "parsed_intent": {},
        "policy_data": {},
        "compliance_results": {},
        "ticket_data": None,
        "reply_data": None,
        "issues_detected": [],
        "tools_called": [],
        "decision": None,
        "reasoning_summary": ""
    }
    
    print("Invoking Agent Graph with sample support email...")
    print("-" * 50)
    
    # Run graph
    try:
        final_state = graph.invoke(initial_state)
        print("-" * 50)
        print("\nAgent Execution Completed successfully.")
        
        # Get compiled final JSON output
        final_output = final_state.get("final_json", {})
        
        print("\n=== FINAL OUTPUT JSON ===")
        print(json.dumps(final_output, indent=2))
        print("=========================")
        
        # Also print email reply content for human reference
        if final_state.get("reply_data"):
            print("\n=== CONFIRMATION REPLY EMAIL ===")
            print(f"To: {final_state['reply_data']['to']}")
            print(f"Subject: {final_state['reply_data']['subject']}")
            print("-" * 30)
            print(final_state['reply_data']['body'])
            print("================================")
            
    except Exception as e:
        print(f"Error executing agent graph: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    main()
