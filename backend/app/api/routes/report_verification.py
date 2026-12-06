from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.services.report_verification import (
    AssetType,
    ReportVerificationResponse,
    get_report_verification,
    resolve_verification_asset,
)

router = APIRouter(prefix="/report-verification", tags=["Report verification"])

DbSession = Annotated[Session, Depends(get_db)]


@router.get("/{reference}", response_model=ReportVerificationResponse)
def read_report_verification(reference: str, db: DbSession) -> ReportVerificationResponse:
    return get_report_verification(db, reference)


@router.get("/{reference}/assets/{asset_type}")
def read_report_verification_asset(
    reference: str,
    asset_type: AssetType,
    db: DbSession,
) -> FileResponse:
    resolved = resolve_verification_asset(db, reference, asset_type)
    if resolved is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Report verification asset not found.",
        )
    path, media_type = resolved
    return FileResponse(
        path,
        media_type=media_type,
        headers={"Cache-Control": "no-store, private", "Pragma": "no-cache"},
    )
