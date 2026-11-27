"""Optional Langfuse spans containing operational metadata only."""

from contextlib import contextmanager
from functools import lru_cache
import logging
from time import perf_counter
from typing import Iterator

from app.config import get_settings


logger = logging.getLogger(__name__)


def _enabled() -> bool:
    settings = get_settings()
    return bool(
        settings.langfuse_tracing_enabled
        and settings.langfuse_public_key
        and settings.langfuse_secret_key
    )


@lru_cache(maxsize=1)
def _client():
    # BaseSettings also reads .env; the SDK reads only process environment.
    from langfuse import Langfuse
    from langfuse.span_filter import is_langfuse_span

    settings = get_settings()
    return Langfuse(
        public_key=settings.langfuse_public_key,
        secret_key=settings.langfuse_secret_key,
        base_url=settings.langfuse_base_url,
        sample_rate=settings.langfuse_sample_rate,
        should_export_span=is_langfuse_span,
    )


@contextmanager
def observe(
    name: str,
    *,
    metadata: dict | None = None,
    as_type: str = "span",
    model: str | None = None,
) -> Iterator[object | None]:
    """Keep telemetry errors and business exception text out of exported spans."""
    if not _enabled():
        yield None
        return

    try:
        options = {"name": name, "as_type": as_type, "metadata": metadata or {}}
        if model:
            options["model"] = model
        manager = _client().start_as_current_observation(**options)
        span = manager.__enter__()
    except Exception as error:
        logger.warning("Falha ao iniciar observacao Langfuse: %s", type(error).__name__)
        yield None
        return

    try:
        yield span
    finally:
        # Passing the exception to the SDK could export comment or prompt text.
        try:
            manager.__exit__(None, None, None)
        except Exception as error:
            logger.warning("Falha ao finalizar observacao Langfuse: %s", type(error).__name__)


def finish(
    span: object | None,
    started_at: float,
    status: str,
    *,
    metadata: dict | None = None,
    model: str | None = None,
    usage: dict[str, int] | None = None,
) -> None:
    if span is None:
        return
    try:
        fields = {
            "metadata": {
                "status": status,
                "duration_ms": max(0, round((perf_counter() - started_at) * 1000)),
                **(metadata or {}),
            },
            "level": "ERROR" if status == "failure" else "DEFAULT",
        }
        if model:
            fields["model"] = model
        if usage:
            fields["usage_details"] = usage
        span.update(**fields)
    except Exception as error:
        logger.warning("Falha ao atualizar observacao Langfuse: %s", type(error).__name__)


def provider_usage(response: object) -> dict[str, int]:
    """Read provider totals once; reasoning/cache tokens are subsets."""
    usage = getattr(response, "usage_metadata", None)
    if isinstance(usage, dict):
        source = usage
        keys = {"input": "input_tokens", "output": "output_tokens", "total": "total_tokens"}
    else:
        metadata = getattr(response, "response_metadata", None)
        source = metadata.get("token_usage", {}) if isinstance(metadata, dict) else {}
        keys = {"input": "prompt_tokens", "output": "completion_tokens", "total": "total_tokens"}
    return {
        target: source[key]
        for target, key in keys.items()
        if isinstance(source, dict)
        and isinstance(source.get(key), int)
        and not isinstance(source[key], bool)
        and source[key] >= 0
    }
