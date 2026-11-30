"""Static safety checks for the proposed AI HQ registry migration.

These tests do not connect to or mutate a database. Live RLS behavior must be
verified against a disposable/test Supabase project before production review.
"""
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parent
SQL = (ROOT / "AI-HQ-TASK-REGISTRY-MIGRATION.sql").read_text(encoding="utf-8")
NORMALIZED = re.sub(r"\s+", " ", SQL.lower())

class AIHQTaskRegistryMigrationTests(unittest.TestCase):
    def test_both_tables_are_created_and_rls_is_enabled(self):
        self.assertIn("create table public.ai_hq_tasks", NORMALIZED)
        self.assertIn("create table public.ai_hq_task_events", NORMALIZED)
        self.assertGreaterEqual(NORMALIZED.count("enable row level security"), 2)

    def test_anonymous_and_service_role_table_privileges_are_revoked(self):
        for table in ("ai_hq_tasks", "ai_hq_task_events"):
            self.assertIn(
                f"revoke all on table public.{table} from public, anon, authenticated, service_role",
                NORMALIZED,
            )
        self.assertNotIn("grant all on table public.ai_hq_tasks", NORMALIZED)
        self.assertNotIn("grant all on table public.ai_hq_task_events", NORMALIZED)

    def test_creator_and_assignee_visibility_requires_an_active_profile(self):
        self.assertIn("p.active = true", NORMALIZED)
        self.assertIn("from public.profiles p", NORMALIZED)
        self.assertIn("created_by = (select auth.uid())", NORMALIZED)
        self.assertIn("assigned_to = (select auth.uid())", NORMALIZED)

    def test_task_grants_are_limited_to_select_insert_update(self):
        self.assertIn(
            "grant select, insert, update on table public.ai_hq_tasks to authenticated",
            NORMALIZED,
        )
        self.assertNotIn("grant delete on table public.ai_hq_tasks", NORMALIZED)
        self.assertNotIn("grant truncate on table public.ai_hq_tasks", NORMALIZED)

    def test_event_table_is_read_only_to_authenticated_clients(self):
        self.assertIn(
            "grant select on table public.ai_hq_task_events to authenticated",
            NORMALIZED,
        )
        self.assertNotIn("grant insert on table public.ai_hq_task_events", NORMALIZED)
        self.assertNotIn("grant update on table public.ai_hq_task_events", NORMALIZED)
        self.assertNotIn("grant delete on table public.ai_hq_task_events", NORMALIZED)

    def test_private_safe_ai_hq_helper_uses_existing_profile_permissions(self):
        self.assertIn("create or replace function private.can_ai_hq(p_action text)", NORMALIZED)
        self.assertIn("p.permissions -> 'ai_hq' ->> p_action", NORMALIZED)
        self.assertIn("p.role = 'owner'", NORMALIZED)
        self.assertIn("private.can_ai_hq('view')", NORMALIZED)
        self.assertIn("private.can_ai_hq('edit')", NORMALIZED)
        self.assertIn("private.can_ai_hq('approve')", NORMALIZED)
        self.assertNotIn("public.can_crm('ai_hq'", NORMALIZED)
        self.assertIn("grant usage on schema private to authenticated", NORMALIZED)

    def test_execution_is_locked_false_in_schema_and_write_policies(self):
        self.assertIn("constraint ai_hq_tasks_execution_locked check (execution_enabled = false)", NORMALIZED)
        self.assertGreaterEqual(NORMALIZED.count("execution_enabled = false"), 2)
        self.assertIn("ai hq task execution is disabled", NORMALIZED)

    def test_new_tasks_start_pending_and_require_approval(self):
        self.assertIn("approval_required boolean not null default true", NORMALIZED)
        self.assertIn("approval_status text not null default 'pending'", NORMALIZED)
        self.assertIn("approval_status = 'pending'", NORMALIZED)
        self.assertIn("ai hq tasks must be approved before work starts or completes", NORMALIZED)
        self.assertIn("ai hq approval permission is required for approval decisions", NORMALIZED)

    def test_task_creator_and_identity_cannot_be_rewritten(self):
        self.assertIn("new.created_by is distinct from old.created_by", NORMALIZED)
        self.assertIn("new.id is distinct from old.id", NORMALIZED)
        self.assertIn("new.created_at is distinct from old.created_at", NORMALIZED)

    def test_event_writer_is_private_and_fixed_search_path(self):
        self.assertIn("create schema if not exists private", NORMALIZED)
        self.assertIn("security definer set search_path = ''", NORMALIZED)
        self.assertIn("v_actor uuid := auth.uid()", NORMALIZED)
        self.assertIn("revoke all on function private.record_ai_hq_task_event()", NORMALIZED)

    def test_event_log_does_not_copy_task_text_or_plan(self):
        self.assertNotIn("jsonb_build_object('title', new.title", NORMALIZED)
        self.assertNotIn("jsonb_build_object('description', new.description", NORMALIZED)
        self.assertNotIn("jsonb_build_object('plan', new.plan", NORMALIZED)
        self.assertIn("'description_changed', true", NORMALIZED)
        self.assertIn("'plan_updated', true", NORMALIZED)

    def test_no_destructive_or_remote_apply_statements(self):
        for forbidden in ("drop table", "drop schema", "truncate table", "supabase db push", "apply_migration"):
            self.assertNotIn(forbidden, NORMALIZED)

if __name__ == "__main__":
    unittest.main()
