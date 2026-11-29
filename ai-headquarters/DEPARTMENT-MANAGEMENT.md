# Department management and daily reporting

## Departments

The registry defines the AI CEO plus Marketing & Growth, Sales & Acquisition, Operations, Finance, Technology, Customer Care, and Compliance & QA.

## Commands

Run these from the `ai-headquarters` directory:

```sh
python department_manager.py departments
python department_manager.py report
```

The daily report aggregates only local task-register records. Sales, revenue and customer totals remain null until trusted data sources are deliberately integrated. The report records zero automated actions because this component does not execute tasks.

## Task status changes

The `update_task_status(task_id, status)` function supports `queued`, `in_progress`, `blocked`, `completed`, and `awaiting_approval`. Every change is appended to the local audit log. It refuses to update a task whose `execution_enabled` value is not explicitly false.

Status means workflow tracking only. Marking a task completed is a human-entered status and does not prove an external action occurred.

## Safety

This module has no CRM, email, telephony, payment or production-system integration. It stores local JSON only.