"""Add school subscriptions

Revision ID: d4e5f6a7b8c9
Revises: c3d4e5f6a7b8
Create Date: 2026-11-22 12:00:00.000000
"""

from alembic import op
import sqlalchemy as sa

revision = "d4e5f6a7b8c9"
down_revision = "c3d4e5f6a7b8"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "school_subscriptions",
        sa.Column("school_id", sa.CHAR(length=32), nullable=False),
        sa.Column("plan_name", sa.String(length=120), nullable=True),
        sa.Column("duration_days", sa.Integer(), nullable=True),
        sa.Column("max_active_students", sa.Integer(), nullable=True),
        sa.Column("max_active_teachers", sa.Integer(), nullable=True),
        sa.Column("max_active_form_master_assignments", sa.Integer(), nullable=True),
        sa.Column("starts_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "provisioning_state",
            sa.Enum("not_configured", "pending_activation", "configured", name="subscriptionprovisioningstate", native_enum=False),
            nullable=False,
            server_default='not_configured',
        ),
        sa.Column("last_action", sa.String(length=40), nullable=True),
        sa.Column("last_action_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_action_by_user_id", sa.CHAR(length=32), nullable=True),
        sa.Column("id", sa.CHAR(length=32), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.CheckConstraint(
            "provisioning_state != 'configured' OR (plan_name IS NOT NULL AND duration_days IS NOT NULL AND max_active_students IS NOT NULL AND max_active_teachers IS NOT NULL AND max_active_form_master_assignments IS NOT NULL AND starts_at IS NOT NULL AND expires_at IS NOT NULL)",
            name="ck_school_subscriptions_configured_fields",
        ),
        sa.CheckConstraint("duration_days IS NULL OR duration_days > 0", name="ck_school_subscriptions_duration_positive"),
        sa.CheckConstraint("max_active_students IS NULL OR max_active_students >= 0", name="ck_school_subscriptions_max_students_non_negative"),
        sa.CheckConstraint("max_active_teachers IS NULL OR max_active_teachers >= 0", name="ck_school_subscriptions_max_teachers_non_negative"),
        sa.CheckConstraint("max_active_form_master_assignments IS NULL OR max_active_form_master_assignments >= 0", name="ck_school_subscriptions_max_form_master_non_negative"),
        sa.ForeignKeyConstraint(["last_action_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["school_id"], ["schools.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("school_id", name="uq_school_subscriptions_school_id"),
    )
    op.create_index(op.f("ix_school_subscriptions_school_id"), "school_subscriptions", ["school_id"], unique=False)

    # Backfill existing schools as NOT_CONFIGURED. New schools created after rollout
    # are marked PENDING_ACTIVATION in application code.
    bind = op.get_bind()
    bind.execute(sa.text(
        """
        INSERT INTO school_subscriptions (
            id, school_id, provisioning_state, created_at, updated_at
        )
        SELECT lower(hex(randomblob(16))), id, 'not_configured', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP
        FROM schools
        WHERE id NOT IN (SELECT school_id FROM school_subscriptions)
        """
    ))


def downgrade() -> None:
    op.drop_index(op.f("ix_school_subscriptions_school_id"), table_name="school_subscriptions")
    op.drop_table("school_subscriptions")
