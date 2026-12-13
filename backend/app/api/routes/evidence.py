"""证据路由：按 ID 读取单条证据详情。"""

from fastapi import APIRouter, Depends

from app.core.errors import AppError, ErrorCode
from app.db.session import get_db_session
from app.deps.auth import get_current_user
from app.repositories.postgres.evidence import PostgresEvidenceRepository
from app.repositories.users import User
from app.schemas.common import DataResponse
from app.schemas.evidence import EvidenceOut, evidence_to_out

router = APIRouter(prefix="/evidence", tags=["evidence"])


@router.get("/{evidence_id}", response_model=DataResponse[EvidenceOut])
def get_evidence(
    evidence_id: str,
    user: User = Depends(get_current_user),
    session=Depends(get_db_session),
) -> DataResponse[EvidenceOut]:
    evidence = PostgresEvidenceRepository(session).get_for_user(
        evidence_id, user.id
    )
    if evidence is None:
        raise AppError(404, ErrorCode.RESOURCE_NOT_FOUND, "证据不存在")
    return DataResponse[EvidenceOut](data=evidence_to_out(evidence))
