import os
from uuid import uuid4

from app.auth.security import hash_password
from app.core.config import get_settings
from app.models.enums import RoleScope
from app.models.identity import Role, User
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

settings = get_settings()

if settings.environment != "production":
    raise SystemExit("bootstrap_platform_admin.py is only available in production.")

email = os.getenv("PLATFORM_ADMIN_EMAIL", "").strip().lower()
password = os.getenv("PLATFORM_ADMIN_PASSWORD", "")
first_name = os.getenv("PLATFORM_ADMIN_FIRST_NAME", "Platform").strip()
last_name = os.getenv("PLATFORM_ADMIN_LAST_NAME", "Admin").strip()

if not email or "@" not in email:
    raise SystemExit("PLATFORM_ADMIN_EMAIL must contain a valid email address.")

if len(password) < 16:
    raise SystemExit("PLATFORM_ADMIN_PASSWORD must be at least 16 characters.")

if not first_name or not last_name:
    raise SystemExit("PLATFORM_ADMIN_FIRST_NAME and PLATFORM_ADMIN_LAST_NAME are required.")

engine = create_engine(settings.database_url, pool_pre_ping=True)

role_specs = {
    "platform_super_admin": ("Platform Super Admin", RoleScope.PLATFORM),
    "school_admin": ("School Administrator", RoleScope.SCHOOL),
    "teacher": ("Teacher", RoleScope.SCHOOL),
    "accountant": ("Accountant", RoleScope.SCHOOL),
    "principal": ("Principal", RoleScope.SCHOOL),
    "student": ("Student", RoleScope.SCHOOL),
    "parent": ("Parent", RoleScope.SCHOOL),
}

with Session(engine) as db:
    roles = {}
    for code, (name, scope) in role_specs.items():
        role = db.scalar(select(Role).where(Role.code == code))
        if role is None:
            role = Role(id=uuid4(), code=code, name=name, scope=scope, is_system=True)
            db.add(role)
            db.flush()
        roles[code] = role

    user = db.scalar(select(User).where(User.email == email))
    if user is None:
        user = User(
            id=uuid4(),
            email=email,
            password_hash=hash_password(password),
            first_name=first_name,
            last_name=last_name,
            school_id=None,
            role_id=roles["platform_super_admin"].id,
            is_active=True,
        )
        db.add(user)
    elif user.role_id != roles["platform_super_admin"].id:
        raise SystemExit("PLATFORM_ADMIN_EMAIL already belongs to a non-platform user.")

    db.commit()

print(f"Platform admin ready: {email}")
