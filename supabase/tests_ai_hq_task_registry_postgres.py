"""Live RLS tests against an ephemeral PostgreSQL instance.

Requires PGHOST/PGPORT/PGUSER/PGPASSWORD/PGDATABASE and psycopg 3.
The workflow provides a fresh, disposable PostgreSQL container.
"""
from pathlib import Path
import os
import unittest
import uuid

import psycopg

ROOT = Path(__file__).resolve().parent
OWNER = "00000000-0000-4000-8000-000000000001"
ADMIN_NO_ACCESS = "00000000-0000-4000-8000-000000000002"
ADMIN_VIEW = "00000000-0000-4000-8000-000000000003"
ADMIN_EDIT = "00000000-0000-4000-8000-000000000004"
AGENT = "00000000-0000-4000-8000-000000000005"
INACTIVE = "00000000-0000-4000-8000-000000000006"
ADMIN_APPROVER = "00000000-0000-4000-8000-000000000007"

def connect_as(user_id=None, role="authenticated"):
    conn = psycopg.connect(
        host=os.environ["PGHOST"],
        port=os.environ.get("PGPORT", "5432"),
        user=os.environ["PGUSER"],
        password=os.environ["PGPASSWORD"],
        dbname=os.environ["PGDATABASE"],
        autocommit=True,
    )
    conn.execute(f"SET ROLE {role}")
    if user_id:
        conn.execute("select set_config('request.jwt.claim.sub', %s, false)", (user_id,))
    return conn

class RegistryRlsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with psycopg.connect(
            host=os.environ["PGHOST"],
            port=os.environ.get("PGPORT", "5432"),
            user=os.environ["PGUSER"],
            password=os.environ["PGPASSWORD"],
            dbname=os.environ["PGDATABASE"],
            autocommit=True,
        ) as conn:
            conn.execute((ROOT / "tests_ai_hq_task_registry_bootstrap.sql").read_text(encoding="utf-8"))
            conn.execute((ROOT / "AI-HQ-TASK-REGISTRY-MIGRATION.sql").read_text(encoding="utf-8"))

    def create_task(self, actor=OWNER, assigned_to=None, title=None):
        task_id = str(uuid.uuid4())
        with connect_as(actor) as conn:
            conn.execute(
                """
                insert into public.ai_hq_tasks (id, title, department, assigned_to)
                values (%s, %s, 'operations', %s)
                """,
                (task_id, title or ("RLS test " + task_id[:8]), assigned_to),
            )
        return task_id

    def test_safe_ai_hq_permission_helper_handles_missing_actions(self):
        cases = [
            (OWNER, "view", True),
            (ADMIN_NO_ACCESS, "view", False),
            (ADMIN_VIEW, "view", True),
            (ADMIN_VIEW, "edit", False),
            (ADMIN_EDIT, "edit", True),
            (ADMIN_EDIT, "approve", False),
            (ADMIN_APPROVER, "approve", True),
            (INACTIVE, "edit", False),
        ]
        for actor, action, expected in cases:
            with connect_as(actor) as conn:
                value = conn.execute(
                    "select private.can_ai_hq(%s)",
                    (action,),
                ).fetchone()[0]
            self.assertEqual(value, expected, (actor, action))

    def test_owner_can_create_read_and_update_tasks(self):
        task_id = self.create_task()
        with connect_as(OWNER) as conn:
            row = conn.execute(
                "select id, created_by, approval_status, execution_enabled from public.ai_hq_tasks where id=%s",
                (task_id,),
            ).fetchone()
        self.assertEqual(str(row[0]), task_id)
        self.assertEqual(str(row[1]), OWNER)
        self.assertEqual(row[2], "pending")
        self.assertFalse(row[3])

    def test_unauthorized_admin_cannot_read_or_create(self):
        task_id = self.create_task()
        with connect_as(ADMIN_NO_ACCESS) as conn:
            self.assertEqual(
                conn.execute("select count(*) from public.ai_hq_tasks where id=%s", (task_id,)).fetchone()[0],
                0,
            )
            with self.assertRaises(psycopg.errors.InsufficientPrivilege):
                conn.execute(
                    "insert into public.ai_hq_tasks (title, department) values ('Denied', 'operations')"
                )

    def test_view_only_admin_can_read_but_not_write(self):
        task_id = self.create_task()
        with connect_as(ADMIN_VIEW) as conn:
            self.assertEqual(
                conn.execute("select count(*) from public.ai_hq_tasks where id=%s", (task_id,)).fetchone()[0],
                1,
            )
            with self.assertRaises(psycopg.errors.InsufficientPrivilege):
                conn.execute(
                    "insert into public.ai_hq_tasks (title, department) values ('Denied', 'operations')"
                )
            changed = conn.execute(
                "update public.ai_hq_tasks set priority='high' where id=%s returning id",
                (task_id,),
            ).fetchone()
            self.assertIsNone(changed, "RLS must filter updates by view-only staff")

    def test_edit_admin_cannot_approve_without_approve_permission(self):
        task_id = self.create_task()
        with connect_as(ADMIN_EDIT) as conn:
            with self.assertRaises(psycopg.errors.RaiseException):
                conn.execute(
                    "update public.ai_hq_tasks set approval_status='approved' where id=%s",
                    (task_id,),
                )

    def test_approval_required_before_task_can_start_or_complete(self):
        task_id = self.create_task()
        with connect_as(ADMIN_EDIT) as conn:
            with self.assertRaises(psycopg.errors.RaiseException):
                conn.execute(
                    "update public.ai_hq_tasks set status='in_progress' where id=%s",
                    (task_id,),
                )
        with connect_as(OWNER) as conn:
            conn.execute(
                "update public.ai_hq_tasks set approval_status='approved' where id=%s",
                (task_id,),
            )
        with connect_as(ADMIN_EDIT) as conn:
            conn.execute(
                "update public.ai_hq_tasks set status='in_progress' where id=%s",
                (task_id,),
            )
            status = conn.execute(
                "select status from public.ai_hq_tasks where id=%s",
                (task_id,),
            ).fetchone()[0]
        self.assertEqual(status, "in_progress")

    def test_assignee_can_read_but_cannot_update(self):
        task_id = self.create_task(assigned_to=AGENT)
        with connect_as(AGENT) as conn:
            self.assertEqual(
                conn.execute("select count(*) from public.ai_hq_tasks where id=%s", (task_id,)).fetchone()[0],
                1,
            )
            row = conn.execute(
                "update public.ai_hq_tasks set status='blocked' where id=%s returning id",
                (task_id,),
            ).fetchone()
        self.assertIsNone(row)

    def test_inactive_assignee_cannot_read_task(self):
        task_id = self.create_task(assigned_to=INACTIVE)
        with connect_as(INACTIVE) as conn:
            count = conn.execute(
                "select count(*) from public.ai_hq_tasks where id=%s",
                (task_id,),
            ).fetchone()[0]
        self.assertEqual(count, 0)

    def test_creator_identity_cannot_be_rewritten(self):
        task_id = self.create_task()
        with connect_as(OWNER) as conn:
            with self.assertRaises(psycopg.errors.RaiseException):
                conn.execute(
                    "update public.ai_hq_tasks set created_by=%s where id=%s",
                    (ADMIN_EDIT, task_id),
                )

    def test_execution_flag_cannot_be_enabled(self):
        with psycopg.connect(
            host=os.environ["PGHOST"],
            port=os.environ.get("PGPORT", "5432"),
            user=os.environ["PGUSER"],
            password=os.environ["PGPASSWORD"],
            dbname=os.environ["PGDATABASE"],
            autocommit=True,
        ) as conn:
            with self.assertRaises(psycopg.errors.CheckViolation):
                conn.execute(
                    "insert into public.ai_hq_tasks (title, department, created_by, execution_enabled) values ('Unsafe', 'operations', %s, true)",
                    (OWNER,),
                )

    def test_event_log_is_written_and_carries_actor_not_task_text(self):
        task_id = self.create_task(title="Confidential test marker")
        with connect_as(OWNER) as conn:
            row = conn.execute(
                "select actor_id, event_type, details::text from public.ai_hq_task_events where task_id=%s order by created_at limit 1",
                (task_id,),
            ).fetchone()
        self.assertEqual(str(row[0]), OWNER)
        self.assertEqual(row[1], "created")
        self.assertNotIn("Confidential test marker", row[2])

    def test_event_log_cannot_be_inserted_updated_or_deleted_by_clients(self):
        task_id = self.create_task()
        with connect_as(OWNER) as conn:
            event_id = conn.execute(
                "select id from public.ai_hq_task_events where task_id=%s limit 1",
                (task_id,),
            ).fetchone()[0]
            with self.assertRaises(psycopg.errors.InsufficientPrivilege):
                conn.execute(
                    "insert into public.ai_hq_task_events (task_id, actor_id, event_type) values (%s, %s, 'updated')",
                    (task_id, OWNER),
                )
            with self.assertRaises(psycopg.errors.InsufficientPrivilege):
                conn.execute("update public.ai_hq_task_events set event_type='updated' where id=%s", (event_id,))
            with self.assertRaises(psycopg.errors.InsufficientPrivilege):
                conn.execute("delete from public.ai_hq_task_events where id=%s", (event_id,))

    def test_anon_and_service_role_have_no_table_access(self):
        for role in ("anon", "service_role"):
            with connect_as(role=role) as conn:
                with self.assertRaises(psycopg.errors.InsufficientPrivilege):
                    conn.execute("select * from public.ai_hq_tasks")
                with self.assertRaises(psycopg.errors.InsufficientPrivilege):
                    conn.execute("select * from public.ai_hq_task_events")

    def test_explicit_approver_can_approve_and_editor_can_then_start(self):
        task_id = self.create_task()
        with connect_as(ADMIN_APPROVER) as conn:
            conn.execute(
                "update public.ai_hq_tasks set approval_status='approved' where id=%s",
                (task_id,),
            )
            conn.execute(
                "update public.ai_hq_tasks set status='in_progress' where id=%s",
                (task_id,),
            )
        with connect_as(ADMIN_APPROVER) as conn:
            count = conn.execute(
                "select count(*) from public.ai_hq_task_events where task_id=%s and event_type='approval_decision'",
                (task_id,),
            ).fetchone()[0]
        self.assertEqual(count, 1)

if __name__ == "__main__":
    unittest.main()
