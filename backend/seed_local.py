from uuid import uuid4

from app.auth.security import hash_password
from app.core.config import get_settings
from app.models.enums import RoleScope
from app.models.identity import Role, User
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

settings = get_settings()

if settings.environment == "production":
    raise SystemExit(
        "seed_local.py is for local development only. "
        "Use bootstrap_platform_admin.py in production."
    )

engine = create_engine(settings.database_url)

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

    email = "platform@edusphere.dev"
    user = db.scalar(select(User).where(User.email == email))
    if user is None:
        legacy = db.scalar(select(User).where(User.email == "platform@edusphere.local"))
        if legacy is None:
            user = User(
                id=uuid4(),
                email=email,
                password_hash=hash_password("PlatformPass123!"),
                first_name="Platform",
                last_name="Admin",
                school_id=None,
                role_id=roles["platform_super_admin"].id,
                is_active=True,
            )
            db.add(user)
        else:
            legacy.email = email

    db.commit()

print("Seeded: platform@edusphere.dev / PlatformPass123!")
