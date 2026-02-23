#!/bin/bash
# Start BO27 application

set -e

# Load environment variables
if [ -f .env ]; then
    export $(grep -v '^#' .env | xargs)
fi

# Default values
HOST=${HOST:-0.0.0.0}
PORT=${PORT:-2727}
WORKERS=${WORKERS:-1}
DEBUG=${DEBUG:-false}

echo "Starting BO27..."
echo "Host: $HOST"
echo "Port: $PORT"
echo "Debug: $DEBUG"

if [ "$DEBUG" = "true" ]; then
    # Development mode with auto-reload
    python -m uvicorn main:app --host "$HOST" --port "$PORT" --reload
else
    # Production mode with gunicorn
    python -m gunicorn main:app \
        --bind "$HOST:$PORT" \
        --workers "$WORKERS" \
        --worker-class uvicorn.workers.UvicornWorker \
        --access-logfile - \
        --error-logfile -
fi
