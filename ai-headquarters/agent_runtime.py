#!/usr/bin/env python3
"""Local department planning runtime for Alpha Nation AI HQ.

The AI CEO uses a validated built-in playbook; seven specialist roles share one local Ollama model.
This is a planning assistant, not an autonomous action engine. No external business actions are available.
"""
from __future__ import annotations
import argparse
import json
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from model_client import build_plan, check_model, ModelUnavailable, ModelResponseError

AGENTS = {
    "ceo": {"name": "AI CEO", "department": "ceo", "mission": "Prioritize consumer customer acquisition and coordinate the eight department workspaces."},
    "marketing": {"name": "Marketing & Growth", "department": "marketing", "mission": "Nationwide technical SEO, campaign content, AI-search discoverability and organic distribution."},
    "acquisition": {"name": "Sales & Acquisition", "department": "acquisition", "mission": "Consumer inquiry qualification, campaign routing, lead quality and licensed-agent handoff."},
    "operations": {"name": "Operations", "department": "operations", "mission": "Website-to-CRM lead operations, routing, duplicate prevention and workflow recovery."},
    "finance": {"name": "Finance", "department": "finance", "mission": "Commission, payout, retention and reconciliation analysis."},
    "technology": {"name": "Technology", "department": "technology", "mission": "Software architecture, bugs, tests and deployment readiness."},
    "customer_care": {"name": "Customer Care", "department": "customer_care", "mission": "Approved website answers, inquiry triage and licensed-human handoff."},
    "compliance": {"name": "Compliance & QA", "department": "compliance", "mission": "Campaign-specific consent, state/product licensing, advertising claims, privacy and QA."},
}

def list_agents():
    return [
        { "id": key, **value, "runtime": ("built_in_ceo_playbook" if key == "ceo" else "shared_local_ollama"), "execution_enabled": False }
        for key, value in AGENTS.items()
    ]

def create_plan(request: str, agent_id: str = "ceo"):
    if agent_id not in AGENTS:
        raise ValueError("Unknown agent. Use one of: " + ", ".join(AGENTS))
    if not isinstance(request, str) or not request.strip():
        raise ValueError("A non-empty owner request is required.")
    agent = AGENTS[agent_id]
    plan = build_plan(request, department=agent["department"])
    return {
        "agent_id": agent_id,
        "agent_name": agent["name"],
        "mission": agent["mission"],
        "plan": plan,
        "execution_enabled": False,
        "notice": "Planning only. No calls, messages, payments, policy changes, database writes or deployments were performed."
    }

def main():
    parser = argparse.ArgumentParser(description="Alpha Nation local AI department runtime")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("agents", help="list the eight configured department roles")
    sub.add_parser("health", help="check the local Ollama runtime")
    plan = sub.add_parser("plan", help="ask a department to prepare a plan")
    plan.add_argument("request", nargs="+")
    plan.add_argument("--agent", choices=tuple(AGENTS), default="ceo")
    args = parser.parse_args()
    try:
        if args.command == "agents":
            output = list_agents()
        elif args.command == "health":
            output = check_model()
        else:
            output = create_plan(" ".join(args.request), args.agent)
        print(json.dumps(output, indent=2, ensure_ascii=False))
    except (ModelUnavailable, ModelResponseError, ValueError) as exc:
        parser.exit(2, "AI HQ: " + str(exc) + "\n")

if __name__ == "__main__":
    main()
