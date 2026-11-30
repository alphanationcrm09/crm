#!/usr/bin/env python3
"""Local, deterministic task planner for Alpha Nation AI HQ.

It routes owner requests into a task queue; it does not execute business actions.
"""
from __future__ import annotations
import argparse
import json
import re
import uuid
from datetime import datetime, timezone
from pathlib import Path

BASE = Path(__file__).resolve().parent
DATA = BASE / 'data'
TASKS = DATA / 'tasks.json'
AUDIT = DATA / 'audit.jsonl'

DEPARTMENTS = {
    'technology': ['website', 'code', 'github', 'cloudflare', 'deploy', 'bug', 'software', 'test'],
    'marketing': ['seo', 'marketing', 'content', 'social', 'google', 'keyword', 'campaign'],
    'acquisition': ['lead', 'customer', 'appointment', 'inquiry', 'customer acquisition', 'qualified'],
    'operations': ['crm', 'policy', 'agent', 'carrier', 'follow-up', 'follow up', 'operations'],
    'finance': ['commission', 'payout', 'invoice', 'revenue', 'payment', 'chargeback', 'retention'],
    'customer_care': ['support', 'thank-you', 'thank you', 'reminder', 'customer message'],
    'compliance': ['consent', 'dnc', 'do not call', 'license', 'licensing', 'opt-out', 'opt out'],
}
RESTRICTED_TERMS = [
    'send campaign', 'send sms', 'send email', 'place call', 'make call', 'publish article', 'publish content', 'publish post', 'publish website',
    'pay ', 'issue payment', 'transfer money', 'delete customer', 'delete record',
    'change production database', 'publish campaign', 'bind policy',
]

def now():
    return datetime.now(timezone.utc).isoformat(timespec='seconds')

def route(text):
    normalized = text.lower()
    scores = {name: sum(1 for term in terms if term in normalized) for name, terms in DEPARTMENTS.items()}
    best = max(scores, key=scores.get)
    if scores[best] == 0:
        return 'operations', scores
    return best, scores

def risk_for(text):
    normalized = text.lower()
    if any(term in normalized for term in RESTRICTED_TERMS):
        return 'approval_required'
    if any(term in normalized for term in ['production', 'customer data', 'credentials', 'secret', 'database schema']):
        return 'review_required'
    return 'routine'

def load_tasks():
    if not TASKS.exists():
        return []
    try:
        value = json.loads(TASKS.read_text(encoding='utf-8'))
        return value if isinstance(value, list) else []
    except (json.JSONDecodeError, OSError):
        raise RuntimeError('Task file is unreadable; refusing to overwrite it.')

def record(event):
    DATA.mkdir(parents=True, exist_ok=True)
    with AUDIT.open('a', encoding='utf-8') as stream:
        stream.write(json.dumps(event, ensure_ascii=False) + '\n')

def add_task(description):
    description = description.strip()
    if not description:
        raise ValueError('Task description is required.')
    department, scores = route(description)
    risk = risk_for(description)
    task = {
        'id': str(uuid.uuid4()),
        'description': description,
        'department': department,
        'status': 'awaiting_approval' if risk == 'approval_required' else 'queued',
        'risk': risk,
        'created_at': now(),
        'execution_enabled': False,
        'routing_scores': scores,
    }
    tasks = load_tasks()
    tasks.append(task)
    DATA.mkdir(parents=True, exist_ok=True)
    TASKS.write_text(json.dumps(tasks, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
    record({'at': now(), 'event': 'task_created', 'task_id': task['id'], 'department': department, 'risk': risk})
    return task

def main():
    parser = argparse.ArgumentParser(description='Alpha Nation AI HQ local task planner')
    sub = parser.add_subparsers(dest='command', required=True)
    add = sub.add_parser('add', help='route an owner task into the local queue')
    add.add_argument('description', nargs='+')
    sub.add_parser('list', help='list queued tasks')
    args = parser.parse_args()
    if args.command == 'add':
        task = add_task(' '.join(args.description))
        print(json.dumps(task, indent=2, ensure_ascii=False))
    else:
        print(json.dumps(load_tasks(), indent=2, ensure_ascii=False))

if __name__ == '__main__':
    main()