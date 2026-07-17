import uuid
from urllib.parse import quote

from fastapi import APIRouter, Depends
from fastapi.responses import Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_current_user
from app.core.exceptions import NotFoundError
from app.database.session import get_db
from app.models.user import User
from app.repositories.interview import InterviewRepository
from app.schemas.report import ReportResponse
from app.services.interview import InterviewService
from app.services.report_pdf import ReportPdfService

router = APIRouter(prefix="/reports", tags=["reports"])


@router.get("/{session_id}", response_model=ReportResponse)
async def get_report(
    session_id: uuid.UUID,
    session: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> ReportResponse:
    repository = InterviewRepository(session)
    report = await repository.get_report(session_id, user.id)
    interview = await repository.get_detail(session_id, user.id)
    if report is None or interview is None:
        raise NotFoundError("面试报告尚未生成")
    response = ReportResponse.model_validate(report)
    return response.model_copy(
        update={"question_reviews": InterviewService.build_question_reviews(interview)}
    )


@router.get("/{session_id}/pdf")
async def download_report_pdf(
    session_id: uuid.UUID,
    session: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> Response:
    repository = InterviewRepository(session)
    interview = await repository.get_detail(session_id, user.id)
    report = await repository.get_report(session_id, user.id)
    if interview is None or report is None:
        raise NotFoundError("面试报告尚未生成")
    content = ReportPdfService().build(report, interview)
    filename = quote(f"{interview.position}模拟面试报告.pdf")
    return Response(
        content=content,
        media_type="application/pdf",
        headers={"Content-Disposition": f"attachment; filename*=UTF-8''{filename}"},
    )
