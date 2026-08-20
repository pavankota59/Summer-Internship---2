import sys
import os
import argparse

# Adjust path to resolve project root imports
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.graph import app_graph

def main():
    parser = argparse.ArgumentParser(description="Run AlphaAgents Week 3 Multi-Agent Research Flow")
    parser.add_argument("--query", type=str, default="Analyze Reliance Industries", help="Equity research query")
    args = parser.parse_args()

    print("=" * 70)
    print(f"  ALPHAAGENTS — MULTI-AGENT EQUITY RESEARCH WORKFLOW (WEEK 3)")
    print("=" * 70)
    print(f"Target Query: '{args.query}'\n")

    initial_state = {
        "query": args.query,
        "ticker": "",
        "financial_data": {},
        "web_research": [],
        "news_data": {},
        "draft": "",
        "critic_feedback": [],
        "critic_verdict": "",
        "loop_count": 0,
        "published": False
    }

    print("[Step 1] Invoking LangGraph State Machine...")
    final_state = app_graph.invoke(initial_state)

    print("\n" + "=" * 70)
    print("  WORKFLOW EXECUTION SUMMARY")
    print("=" * 70)
    print(f"Resolved Ticker      : {final_state.get('ticker')}")
    print(f"Financial Data Status: {final_state.get('financial_data', {}).get('success')}")
    print(f"Web Research Items   : {len(final_state.get('web_research', []))}")
    print(f"News Digest Status   : {final_state.get('news_data', {}).get('success')}")
    print(f"Critic Verdict       : {final_state.get('critic_verdict')}")
    print(f"Critic Loop Iterations: {final_state.get('loop_count')}")
    print("=" * 70)

    print("\n--- FINAL GENERATED INVESTMENT MEMO DRAFT ---")
    print(final_state.get("draft", "No draft generated."))

if __name__ == "__main__":
    main()
