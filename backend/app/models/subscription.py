import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Integer, String, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base
from app.models.enums import SubscriptionProvisioningState, enum_type
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin


class SchoolSubscription(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "school_subscriptions"
    __table_args__ = (
        UniqueConstraint("school_id", name="uq_school_subscriptions_school_id"),
        UniqueConstraint("id", "school_id", name="uq_school_subscriptions_id_school_id"),
        CheckConstraint("duration_days > 0", name="subscription_duration_positive"),
        CheckConstraint("max_active_students >= 0", name="subscription_max_students_non_negative"),
        CheckConstraint("max_active_teachers >= 0", name="subscription_max_teachers_non_negative"),
        CheckConstraint(
            "max_active_form_master_assignments >= 0",
            name="subscription_max_form_masters_non_negative",
        ),
    )

    school_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("schools.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    plan_name: Mapped[str | None] = mapped_column(String(120))
    duration_days: Mapped[int | None] = mapped_column(Integer)
    max_active_students: Mapped[int | None] = mapped_column(Integer)
    max_active_teachers: Mapped[int | None] = mapped_column(Integer)
    max_active_form_master_assignments: Mapped[int | None] = mapped_column(Integer)
    starts_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    provisioning_state: Mapped[SubscriptionProvisioningState] = mapped_column(
        enum_type(SubscriptionProvisioningState, "subscription_provisioning_state"),
        nullable=False,
        default=SubscriptionProvisioningState.NOT_CONFIGURED,
    )
    last_action: Mapped[str | None] = mapped_column(String(40))
    last_action_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_action_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
    )

    school = relationship("School", backref="subscription_record")
