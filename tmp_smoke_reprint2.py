import os, tempfile, shutil
from pathlib import Path
from datetime import date, datetime, UTC
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
tmp = Path(tempfile.mkdtemp())
os.environ['DATABASE_URL'] = f"sqlite:///{(tmp/'test.db').as_posix()}"
os.environ['JWT_SECRET_KEY'] = 'x'*64
os.environ['STUDENT_PORTAL_CODE_ENCRYPTION_KEY'] = 'MDEyMzQ1Njc4OWFiY2RlZjAxMjM0NTY3ODlhYmNkZWY='
from app.core.config import get_settings; get_settings.cache_clear()
from app.database.base import Base; import app.models
from app.database.session import get_db
from app.main import app
from app.models.enums import Gender, RoleScope, RoleCode, EnrollmentStatus, ClassSection
from app.models.identity import Role, User
from app.models.school import School
from app.models.people import Student
from app.models.academic import AcademicSession, ClassLevel, ClassArm
from app.models.enrollment import Enrollment
from app.models.student_portal import StudentPortalCredential
from app.auth.security import hash_password
engine = create_engine(os.environ['DATABASE_URL'], connect_args={"check_same_thread": False})
TestingSessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False)
Base.metadata.create_all(bind=engine)
app.dependency_overrides[get_db] = lambda: (lambda db=TestingSessionLocal(): (yield db))()  # wrong, fix below
