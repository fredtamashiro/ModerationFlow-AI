"""Map expected moderation failures to the existing HTTP contract."""

from fastapi import Request
from fastapi.responses import JSONResponse

from app.moderation.errors import (
    AnalysisFailed,
    InvalidModerationInput,
    ModerationError,
    ModerationNotFound,
    ReviewedRunUnavailable,
    SAFE_ANALYSIS_ERROR,
)


INPUT_DETAILS = {
    "limit": "Parametro 'limit' deve estar entre 1 e 100.",
    "offset": "Parametro 'offset' deve ser maior ou igual a 0.",
    "status": "Parametro 'status' invalido.",
    "severity": "Parametro 'severity' invalido.",
    "human_decision": "Campo 'human_decision' invalido.",
    "human_risk_level": "Campo 'human_risk_level' invalido.",
}
NOT_FOUND_DETAILS = {
    "comment": "Comentario nao encontrado.",
    "guideline": "Diretriz nao encontrada.",
    "run": "Execucao de moderacao nao encontrada.",
}


async def moderation_error_handler(_: Request, error: ModerationError) -> JSONResponse:
    if isinstance(error, InvalidModerationInput):
        return JSONResponse(status_code=400, content={"detail": INPUT_DETAILS[error.field]})
    if isinstance(error, ModerationNotFound):
        return JSONResponse(status_code=404, content={"detail": NOT_FOUND_DETAILS[error.entity]})
    if isinstance(error, ReviewedRunUnavailable):
        return JSONResponse(
            status_code=400,
            content={"detail": "Execucao revisada invalida para este comentario."},
        )
    if isinstance(error, AnalysisFailed):
        return JSONResponse(status_code=500, content={"detail": SAFE_ANALYSIS_ERROR})
    raise error
