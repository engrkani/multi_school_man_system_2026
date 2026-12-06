"""Add nursery and primary class sections

Revision ID: c3d4e5f6a7b8
Revises: b2c3d4e5f6a7
Create Date: 2026-11-21 12:00:00.000000

"""

from alembic import op
import sqlalchemy as sa


revision = "c3d4e5f6a7b8"
down_revision = "b2c3d4e5f6a7"
branch_labels = None
depends_on = None

NEW_SECTIONS = "('nursery', 'primary', 'junior_secondary', 'senior_secondary')"
OLD_SECTIONS = "('junior_secondary', 'senior_secondary')"


def _rebuild_class_levels(new_sections_sql: str) -> None:
    bind = op.get_bind()
    if bind.dialect.name != "sqlite":
        with op.batch_alter_table("class_levels", recreate="always") as batch_op:
            batch_op.drop_constraint("ck_class_levels_class_section", type_="check")
            batch_op.create_check_constraint(
                "ck_class_levels_class_section",
                f"section IN {new_sections_sql}",
            )
        return

    op.execute("PRAGMA foreign_keys=OFF")
    op.execute(
        f"""
        CREATE TABLE class_levels__new (
            name VARCHAR(50) NOT NULL,
            code VARCHAR(20),
            section VARCHAR(32) NOT NULL,
            level_order INTEGER NOT NULL,
            is_active BOOLEAN NOT NULL,
            id CHAR(32) NOT NULL,
            school_id CHAR(32) NOT NULL,
            created_at DATETIME DEFAULT (CURRENT_TIMESTAMP) NOT NULL,
            updated_at DATETIME DEFAULT (CURRENT_TIMESTAMP) NOT NULL,
            CONSTRAINT pk_class_levels PRIMARY KEY (id),
            CONSTRAINT ck_class_levels_level_order_positive CHECK (level_order >= 1),
            CONSTRAINT fk_class_levels_school_id_schools FOREIGN KEY(school_id) REFERENCES schools (id) ON DELETE RESTRICT,
            CONSTRAINT uq_class_levels_id_school_id UNIQUE (id, school_id),
            CONSTRAINT uq_class_levels_school_name UNIQUE (school_id, name),
            CONSTRAINT ck_class_levels_class_section CHECK (section IN {new_sections_sql})
        )
        """
    )
    op.execute(
        """
        INSERT INTO class_levels__new (
            name, code, section, level_order, is_active, id, school_id, created_at, updated_at
        )
        SELECT name, code, section, level_order, is_active, id, school_id, created_at, updated_at
        FROM class_levels
        """
    )
    op.execute("DROP TABLE class_levels")
    op.execute("ALTER TABLE class_levels__new RENAME TO class_levels")
    op.execute("CREATE INDEX ix_class_levels_school_id ON class_levels (school_id)")
    op.execute("PRAGMA foreign_keys=ON")


def upgrade() -> None:
    _rebuild_class_levels(NEW_SECTIONS)


def downgrade() -> None:
    bind = op.get_bind()
    existing = bind.execute(
        sa.text(
            "SELECT COUNT(*) FROM class_levels WHERE section IN ('nursery', 'primary')"
        )
    ).scalar_one()
    if existing:
        raise RuntimeError(
            "Cannot downgrade class sections while nursery/primary class levels exist."
        )
    _rebuild_class_levels(OLD_SECTIONS)
