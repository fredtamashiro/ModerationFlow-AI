#!/bin/sh
set -e

export OTEL_SERVICE_NAME="${OTEL_SERVICE_NAME:-moderation-flow-backend}"

uvicorn app.main:app --host 0.0.0.0 --port "${PORT:-8000}"
