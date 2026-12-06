import uuid
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, CheckConstraint, ForeignKey, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base
from app.models.enums import SchoolStatus, SchoolType, enum_type
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.identity import User


class School(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "schools"
    __table_args__ = (
        CheckConstraint("code = upper(code)", name="code_uppercase"),
        CheckConstraint("length(trim(name)) >= 2", name="name_min_length"),
    )

    name: Mapped[str] = mapped_column(String(200), nullable=False)
    code: Mapped[str] = mapped_column(String(20), nullable=False, unique=True)
    motto: Mapped[str | None] = mapped_column(String(255))
    address: Mapped[str | None] = mapped_column(String(500))
    state: Mapped[str | None] = mapped_column(String(100))
    lga: Mapped[str | None] = mapped_column(String(100))
    email: Mapped[str | None] = mapped_column(String(255))
    phone: Mapped[str | None] = mapped_column(String(30))
    logo_path: Mapped[str | None] = mapped_column(String(500))
    principal_name: Mapped[str | None] = mapped_column(String(200))
    school_type: Mapped[SchoolType] = mapped_column(
        enum_type(SchoolType, "school_type"),
        nullable=False,
        default=SchoolType.COMBINED_SECONDARY,
    )
    status: Mapped[SchoolStatus] = mapped_column(
        enum_type(SchoolStatus, "school_status"),
        nullable=False,
        default=SchoolStatus.PENDING,
    )

    settings: Mapped["SchoolSetting | None"] = relationship(
        back_populates="school",
        uselist=False,
    )
    users: Mapped[list["User"]] = relationship(back_populates="school")


class SchoolSetting(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "school_settings"
    __table_args__ = (
        UniqueConstraint("school_id", name="uq_school_settings_school_id"),
        UniqueConstraint("id", "school_id", name="uq_school_settings_id_school_id"),
        CheckConstraint(
            "result_pass_mark >= 0 AND result_pass_mark <= 100", name="pass_mark_range"
        ),
    )

    school_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("schools.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    result_pass_mark: Mapped[Decimal] = mapped_column(
        Numeric(5, 2), nullable=False, default=Decimal("40.00")
    )
    show_class_position: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    show_subject_position: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    show_attendance: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    principal_signature_path: Mapped[str | None] = mapped_column(String(500))
    school_stamp_path: Mapped[str | None] = mapped_column(String(500))
    report_card_footer_note: Mapped[str | None] = mapped_column(Text)

    school: Mapped[School] = relationship(back_populates="settings")
