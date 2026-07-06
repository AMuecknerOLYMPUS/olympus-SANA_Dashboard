#!/usr/bin/env bash
set -Eeuo pipefail

# Build script for React frontend + Python backend container image
# Assumptions:
# - frontend/ contains the React app
# - backend/ contains the Flask/Gunicorn backend
# - frontend build output is copied to backend/htmlBuild/ before docker compose build
# - docker-compose.yml references dockerfile

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

FRONTEND_DIR="frontend"
BACKEND_DIR="backend"
TARGET_DIR="$BACKEND_DIR/htmlBuild"
TARGET_STATIC_DIR="$TARGET_DIR/static"
FRONTEND_BUILD_DIR="$FRONTEND_DIR/build"
CONFIG_HTML_SRC="$FRONTEND_DIR/config.html"
DOCKER_COMPOSE_FILE="docker-compose.yml"
DOCKERFILE_NAME="dockerfile"
IMAGE_NAME="${IMAGE_NAME:-sana-dashboard}"
EXPORT_DIR="${EXPORT_DIR:-dockerimages}"

log() {
  printf '\n[%s] %s\n' "$(date '+%Y-%m-%d %H:%M:%S')" "$*"
}

fail() {
  printf '\nERROR: %s\n' "$*" >&2
  exit 1
}

require_cmd() {
  command -v "$1" >/dev/null 2>&1 || fail "Required command not found: $1"
}

# Preconditions
require_cmd npm
require_cmd docker
require_cmd git
require_cmd gzip

if docker compose version >/dev/null 2>&1; then
  COMPOSE_CMD=(docker compose)
elif command -v docker-compose >/dev/null 2>&1; then
  COMPOSE_CMD=(docker-compose)
else
  fail "Neither 'docker compose' nor 'docker-compose' is available."
fi

[[ -d "$FRONTEND_DIR" ]] || fail "Missing directory: $FRONTEND_DIR"
[[ -d "$BACKEND_DIR" ]] || fail "Missing directory: $BACKEND_DIR"
[[ -f "$DOCKER_COMPOSE_FILE" ]] || fail "Missing file: $DOCKER_COMPOSE_FILE"
[[ -f "$DOCKERFILE_NAME" ]] || fail "Missing file: $DOCKERFILE_NAME"
[[ -f "$FRONTEND_DIR/package.json" ]] || fail "Missing file: $FRONTEND_DIR/package.json"
[[ -f "$BACKEND_DIR/requirements.txt" ]] || fail "Missing file: $BACKEND_DIR/requirements.txt"

GIT_BRANCH="$(git branch --show-current)"
GIT_COMMIT="$(git rev-parse --short HEAD)"
if [[ -z "$GIT_BRANCH" ]]; then
  GIT_BRANCH="detached"
fi

RAW_IMAGE_TAG="${BUILD_IMAGE_TAG:-${GIT_BRANCH}-${GIT_COMMIT}}"
IMAGE_TAG="${RAW_IMAGE_TAG//[^a-zA-Z0-9_.-]/-}"

if [[ -n "$(git status --porcelain)" && "${IMAGE_TAG}" != *"-dirty" ]]; then
  IMAGE_TAG="${IMAGE_TAG}-dirty"
fi

EXPORT_FILE="$EXPORT_DIR/${IMAGE_NAME}_${IMAGE_TAG}.tar.gz"

log "Cleaning old frontend artifacts in $TARGET_DIR"
rm -rf "$TARGET_DIR"
mkdir -p "$TARGET_STATIC_DIR"

log "Installing frontend dependencies"
pushd "$FRONTEND_DIR" >/dev/null
if [[ -f package-lock.json ]]; then
  npm ci
else
  npm install
fi

log "Building React frontend"
npm run build
popd >/dev/null

[[ -d "$FRONTEND_BUILD_DIR" ]] || fail "Expected build output directory not found: $FRONTEND_BUILD_DIR"

log "Copying frontend build artifacts to backend/htmlBuild"
cp -a "$FRONTEND_BUILD_DIR"/. "$TARGET_DIR"/

if [[ -f "$CONFIG_HTML_SRC" ]]; then
  log "Copying optional config.html to $TARGET_STATIC_DIR"
  cp -a "$CONFIG_HTML_SRC" "$TARGET_STATIC_DIR/"
else
  log "Optional file not present, skipping: $CONFIG_HTML_SRC"
fi

log "Building Docker image via compose"
"${COMPOSE_CMD[@]}" build

log "Tagging Docker image"
docker image inspect "$IMAGE_NAME:latest" >/dev/null 2>&1 || fail "Expected Docker image not found: $IMAGE_NAME:latest"
docker tag "$IMAGE_NAME:latest" "$IMAGE_NAME:$IMAGE_TAG"

log "Creating compressed image archive for test system"
mkdir -p "$EXPORT_DIR"
docker save "$IMAGE_NAME:latest" "$IMAGE_NAME:$IMAGE_TAG" | gzip -c > "$EXPORT_FILE"

log "Docker image tags created:"
log "  $IMAGE_NAME:latest"
log "  $IMAGE_NAME:$IMAGE_TAG"
log "Compressed image archive:"
log "  $EXPORT_FILE"
log "Load on test system with:"
log "  docker load -i $EXPORT_FILE"
log "Done. To start the stack, run: ${COMPOSE_CMD[*]} up -d"
