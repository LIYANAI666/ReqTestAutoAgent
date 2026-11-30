"""P0-3 用例双库合一：扩展 test_cases 并搬迁历史 workflow_test_cases

Revision ID: p6_unify_cases
Revises: f1a7c3d92b54
Create Date: 2026-11-23
"""
import json

from alembic import op
import sqlalchemy as sa


revision = "p6_unify_cases"
down_revision = "f1a7c3d92b54"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # 1. test_cases 补齐 V2 追溯字段
    with op.batch_alter_table("test_cases") as batch:
        batch.add_column(sa.Column("case_no", sa.String(length=50), nullable=True))
        batch.add_column(sa.Column("analysis_id", sa.String(length=50), nullable=True))
        batch.add_column(sa.Column("main_function", sa.String(length=200), nullable=True))
        batch.add_column(sa.Column("sub_function", sa.String(length=200), nullable=True))
        batch.add_column(sa.Column("test_point_id", sa.String(length=100), nullable=True))
        batch.add_column(sa.Column("mindmap_version_id", sa.String(length=50), nullable=True))
        batch.add_column(sa.Column("source_refs", sa.JSON(), nullable=True))
        batch.add_column(sa.Column("generation_task_id", sa.String(length=50), nullable=True))
        batch.add_column(sa.Column("test_result", sa.String(length=50), nullable=True))

    with op.batch_alter_table("test_cases", schema=None) as batch:
        batch.create_index("ix_test_cases_case_no", ["case_no"])
        batch.create_index("ix_test_cases_analysis_id", ["analysis_id"])
        batch.create_index("ix_test_cases_test_point_id", ["test_point_id"])
        batch.create_index("ix_test_cases_mindmap_version_id", ["mindmap_version_id"])
        batch.create_index("ix_test_cases_generation_task_id", ["generation_task_id"])

    # 2. workflow_analyses 记录项目/需求归属
    with op.batch_alter_table("workflow_analyses") as batch:
        batch.add_column(sa.Column("project_id", sa.String(length=50), nullable=True))
        batch.add_column(sa.Column("requirement_id", sa.String(length=50), nullable=True))

    with op.batch_alter_table("workflow_analyses", schema=None) as batch:
        batch.create_index("ix_workflow_analyses_project_id", ["project_id"])
        batch.create_index("ix_workflow_analyses_requirement_id", ["requirement_id"])

    # 3. 历史 workflow_test_cases 数据搬迁（保留原表作为历史快照）
    bind = op.get_bind()
    rows = bind.execute(sa.text(
        """
        SELECT w.*, a.project_id AS analysis_project_id, a.requirement_id AS analysis_requirement_id
        FROM workflow_test_cases w
        LEFT JOIN workflow_analyses a ON a.analysis_id = w.analysis_id
        """
    )).mappings().all()

    for row in rows:
        analysis_id = row["analysis_id"] or ""
        case_no = row["case_no"] or f"TC-{row['id']}"
        test_id = f"{analysis_id[-8:] or 'WF'}-{case_no}"
        exists = bind.execute(
            sa.text("SELECT 1 FROM test_cases WHERE test_id = :test_id"),
            {"test_id": test_id},
        ).first()
        if exists:
            continue

        preconditions = row["preconditions"]
        if isinstance(preconditions, str) and preconditions.strip():
            preconditions = json.dumps([preconditions.strip()], ensure_ascii=False)
        else:
            preconditions = "[]"

        steps = row["steps"]
        if not isinstance(steps, str) or not steps.strip():
            steps = "[]"

        source_refs = row["source_refs"]
        if not isinstance(source_refs, str) or not source_refs.strip():
            source_refs = "[]"

        bind.execute(sa.text(
            """
            INSERT INTO test_cases (
                test_id, title, description, test_type, test_method,
                requirement_id, project_id, module, priority, status, user_id,
                preconditions, steps, postconditions, test_data, expected_result,
                is_automated, automation_code, author, reviewer, tags,
                needs_update, update_reason, version, is_deleted, deleted_at,
                created_at, updated_at,
                case_no, analysis_id, main_function, sub_function,
                test_point_id, mindmap_version_id, source_refs,
                generation_task_id, test_result
            ) VALUES (
                :test_id, :title, :description, :test_type, :test_method,
                :requirement_id, :project_id, :module, :priority, :status, :user_id,
                :preconditions, :steps, :postconditions, :test_data, :expected_result,
                :is_automated, :automation_code, :author, :reviewer, :tags,
                :needs_update, :update_reason, :version, :is_deleted, :deleted_at,
                :created_at, :updated_at,
                :case_no, :analysis_id, :main_function, :sub_function,
                :test_point_id, :mindmap_version_id, :source_refs,
                :generation_task_id, :test_result
            )
            """
        ), {
            "test_id": test_id,
            "title": row["title"] or case_no,
            "description": None,
            "test_type": "功能测试",
            "test_method": "场景法",
            "requirement_id": row["analysis_requirement_id"],
            "project_id": row["analysis_project_id"],
            "module": row["main_function"],
            "priority": row["priority"] if row["priority"] in ("P0", "P1", "P2", "P3") else "P2",
            "status": "generated",
            "user_id": row["user_id"],
            "preconditions": preconditions,
            "steps": steps,
            "postconditions": "[]",
            "test_data": None,
            "expected_result": row["expected_result"],
            "is_automated": 0,
            "automation_code": None,
            "author": row["user_id"],
            "reviewer": None,
            "tags": json.dumps(["AI生成"], ensure_ascii=False),
            "needs_update": 1 if row["needs_review"] else 0,
            "update_reason": None,
            "version": 1,
            "is_deleted": 1 if row["is_deleted"] else 0,
            "deleted_at": row["deleted_at"],
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
            "case_no": case_no,
            "analysis_id": analysis_id,
            "main_function": row["main_function"],
            "sub_function": row["sub_function"],
            "test_point_id": row["test_point_id"],
            "mindmap_version_id": row["mindmap_version_id"],
            "source_refs": source_refs,
            "generation_task_id": row["generation_task_id"],
            "test_result": row["test_result"] or "未执行",
        })


def downgrade() -> None:
    bind = op.get_bind()
    # 仅清理由本迁移/新链路写入的 AI 用例
    bind.execute(sa.text("DELETE FROM test_cases WHERE analysis_id IS NOT NULL"))

    with op.batch_alter_table("workflow_analyses", schema=None) as batch:
        batch.drop_index("ix_workflow_analyses_requirement_id")
        batch.drop_index("ix_workflow_analyses_project_id")
        batch.drop_column("requirement_id")
        batch.drop_column("project_id")

    with op.batch_alter_table("test_cases", schema=None) as batch:
        batch.drop_index("ix_test_cases_generation_task_id")
        batch.drop_index("ix_test_cases_mindmap_version_id")
        batch.drop_index("ix_test_cases_test_point_id")
        batch.drop_index("ix_test_cases_analysis_id")
        batch.drop_index("ix_test_cases_case_no")
        batch.drop_column("test_result")
        batch.drop_column("generation_task_id")
        batch.drop_column("source_refs")
        batch.drop_column("mindmap_version_id")
        batch.drop_column("test_point_id")
        batch.drop_column("sub_function")
        batch.drop_column("main_function")
        batch.drop_column("analysis_id")
        batch.drop_column("case_no")
