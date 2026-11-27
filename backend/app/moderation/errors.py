"""Expected moderation failures, independent of HTTP transport."""


SAFE_ANALYSIS_ERROR = "Falha inesperada durante a analise de moderacao."


class ModerationError(Exception):
    """Base class for expected use-case failures."""


class InvalidModerationInput(ModerationError):
    def __init__(self, field: str):
        self.field = field
        super().__init__(field)


class ModerationNotFound(ModerationError):
    def __init__(self, entity: str):
        self.entity = entity
        super().__init__(entity)


class ReviewedRunUnavailable(ModerationError):
    pass


class AnalysisFailed(ModerationError):
    pass
