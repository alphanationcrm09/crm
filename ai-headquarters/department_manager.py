#!/usr/bin/env python3
"""Department registry, task status tracking and factual daily reports."""
from __future__ import annotations
import argparse
import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

BASE = Path(__file__).resolve().parent
DATA = BASE / 'data'
TASKS = DATA / 'tasks.json'
DEPARTMENTS = {
    'ceo': {'name': 'AI CEO', 'purpose': 'Coordinate priorities, delegate work and report to the owner.'},
    'marketing': {'name': 'Marketing & Growth', 'purpose': 'SEO, content, website growth and campaign analysis.'},
    'acquisition': {'name': 'Sales & Acquisition', 'purpose': 'Buyer research, inquiry qualification and appointment routing.'},
    'operations': {'name': 'Operations', 'purpose': 'CRM quality, agent coordination and follow-up queues.'},
    'finance': {'name': 'Finance', 'purpose': 'Commission, payout, retention and invoice reporting.'},
    'technology': {'name': 'Technology', 'purpose': 'Website, CRM development, testing and deployment monitoring.'},
    'customer_care': {'name': 'Customer Care', 'purpose': 'Support triage and approved customer communication drafts.'},
    'compliance': {'name': 'Compliance & QA', 'purpose': 'Consent, DNC, licensing, disclosure and audit checks.'},
}
VALID_STATUSES = {'queued', 'in_progress', 'blocked', 'completed', 'awaiting_approval'}

def load_tasks():
    if not TASKS.exists():
        return []
    try:
        rows = json.loads(TASKS.read_text(encoding='utf-8'))
    except (OSError, json.JSONDecodeError) as exc:
        raise RuntimeError('Task register is unreadable; refusing to generate a report.') from exc
    if not isinstance(rows, list) or not all(isinstance(row, dict) for row in rows):
        raise RuntimeError('Task register has an invalid structure.')
    return rows

def department_overview(tasks=None):
    tasks = load_tasks() if tasks is None else tasks
    output = []
    for key, info in DEPARTMENTS.items():
        assigned = [task for task in tasks if task.get('department') == key]
        counts = Counter(task.get('status', 'unknown') for task in assigned)
        output.append({'id': key, 'name': info['name'], 'purpose': info['purpose'], 'task_count': len(assigned), 'status_counts': dict(counts)})
    return output

def update_task_status(task_id, status):
    if status not in VALID_STATUSES:
        raise ValueError('Unsupported task status.')
    tasks = load_tasks()
    matches = [task for task in tasks if task.get('id') == task_id]
    if len(matches) != 1:
        raise ValueError('Task ID was not found uniquely.')
    task = matches[0]
    if task.get('execution_enabled') is not False:
        raise ValueError('Task execution flag is not safe; manual review required.')
    task['status'] = status
    task['updated_at'] = datetime.now(timezone.utc).isoformat(timespec='seconds')
    DATA.mkdir(parents=True, exist_ok=True)
    TASKS.write_text(json.dumps(tasks, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
    with (DATA / 'audit.jsonl').open('a', encoding='utf-8') as stream:
        stream.write(json.dumps({'at': task['updated_at'], 'event': 'task_status_updated', 'task_id': task_id, 'status': status}) + '\n')
    return task

def daily_report(tasks=None, generated_at=None):
    tasks = load_tasks() if tasks is None else tasks
    generated_at = generated_at or datetime.now(timezone.utc).isoformat(timespec='seconds')
    counts = Counter(task.get('status', 'unknown') for task in tasks)
    risk_counts = Counter(task.get('risk', 'unspecified') for task in tasks)
    departments = department_overview(tasks)
    busiest = sorted(departments, key=lambda row: row['task_count'], reverse=True)
    return {
        'report_type': 'daily_operations_summary',
        'generated_at_utc': generated_at,
        'source': 'local_task_register_only',
        'total_tasks': len(tasks),
        'task_status_counts': dict(counts),
        'risk_counts': dict(risk_counts),
        'departments': departments,
        'highest_task_volume_departments': [row['id'] for row in busiest if row['task_count'] > 0][:3],
        'business_metrics': {'sales': None, 'revenue': None, 'customer_count': None, 'note': 'Not connected; no business performance figures are inferred.'},
        'automated_actions_executed': 0,
    }

def main():
    parser = argparse.ArgumentParser(description='Alpha Nation department registry and daily report')
    parser.add_argument('command', choices=['departments', 'report'])
    args = parser.parse_args()
    if args.command == 'departments':
        print(json.dumps(department_overview(), indent=2, ensure_ascii=False))
    else:
        print(json.dumps(daily_report(), indent=2, ensure_ascii=False))

if __name__ == '__main__':
    main()