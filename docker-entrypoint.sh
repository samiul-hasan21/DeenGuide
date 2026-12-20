#!/bin/sh
# /data is the persistent disk. It keeps the chat memory (SQLite) across deploys.
# The search index is rebuilt from the image whenever a new image is deployed, so data/ edits go live.
set -eu
STORAGE_DIR="${STORAGE_DIR:-/data}"
export STORAGE_DIR
mkdir -p "$STORAGE_DIR"

if [ ! -d "$STORAGE_DIR/chroma" ] || [ "$(cat "$STORAGE_DIR/.build-id" 2>/dev/null || true)" != "$(cat /opt/seed/.build-id)" ]; then
  echo "Installing the search index from the image..."
  rm -rf "$STORAGE_DIR/chroma"
  cp -r /opt/seed/chroma "$STORAGE_DIR/chroma"
  cp /opt/seed/.build-id "$STORAGE_DIR/.build-id"
fi

# ONE worker on purpose: the rate limiter lives in memory and SQLite/Chroma live on one disk.
exec uvicorn api:app --host 0.0.0.0 --port "${PORT:-8000}" --workers 1
