#!/usr/bin/env bash

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
COMPOSE_FILE="$SCRIPT_DIR/compose.yaml"
STACK_FILE="$SCRIPT_DIR/compose-stack.yaml"
ENV_FILE="$SCRIPT_DIR/.env"
ENV_EXAMPLE_FILE="$SCRIPT_DIR/.env.example"
STACK_NAME="loomix"

# Remove only services defined in compose.yaml
function remove_services() {
  if ! command -v yq &>/dev/null; then
    echo "Error: 'yq' is required to parse compose.yaml. Please install it." >&2
    echo "Install yq with one of the following commands, depending on your platform:" >&2
    echo "  macOS:   brew install yq" >&2
    echo "  Ubuntu:  sudo apt-get install yq" >&2
    echo "  RHEL:    sudo yum install yq" >&2
    exit 1
  fi
  echo "Removing services defined in $COMPOSE_FILE..."
  local services=()
  mapfile -t services < <(yq e '.services | keys | .[]' "$COMPOSE_FILE")
  for svc in "${services[@]}"; do
    echo "Removing service: ${STACK_NAME}_${svc}"
    docker service rm "${STACK_NAME}_${svc}" || true
  done
  echo "All defined services removed (if they existed)."
}

function usage() {
  cat <<EOF
Usage: $0 <command> [options]

Commands:
  up [--build]         Compose up (add --build to build images)
  down                 Compose down
  build-push <version> Build and push 'user-api' image to registry (version: dev, stag, prod)
  stack-deploy <env>   Deploy Swarm stack with environment (env: dev, stag, prod) (loads .env)
  stack-remove         Remove Swarm stack
  remove-services      Remove only services defined in compose.yaml (not the whole stack)

Examples:
  $0 up --build
  $0 down
  $0 build-push dev
  $0 stack-deploy dev
  $0 stack-remove
  $0 remove-services
EOF
}

function check_prerequisites() {
  if ! command -v docker &>/dev/null; then
    echo "Error: 'docker' is not installed or not in PATH." >&2
    exit 1
  fi
}

function compose_up() {
  local build_flag=""
  if [[ "${1:-}" == "--build" ]]; then
    build_flag="--build"
  fi
  echo "Starting docker compose up $build_flag..."
  docker compose -f "$COMPOSE_FILE" up -d $build_flag
  echo "Compose up completed."
}

function compose_down() {
  echo "Stopping docker compose..."
  docker compose -f "$COMPOSE_FILE" down
  echo "Compose down completed."
}

function build_push() {
  if [[ $# -ne 1 ]]; then
    echo "Error: build-push requires a version argument (dev, stag, or prod)" >&2
    usage
    exit 1
  fi
  local version="$1"
  if [[ "$version" != "dev" && "$version" != "stag" && "$version" != "prod" ]]; then
    echo "Error: version must be one of: dev, stag, prod" >&2
    exit 1
  fi
  echo "Setting TAG to $version..."
  export TAG="$version"
  echo "Building and pushing 'user-api' image with TAG=$TAG..."
  docker compose -f "$COMPOSE_FILE" build user-api --push
  echo "Build and push completed."
}

function stack_deploy() {
  if [[ $# -ne 1 ]]; then
    echo "Error: stack-deploy requires an environment argument (dev, stag, or prod)" >&2
    usage
    exit 1
  fi
  local env="$1"
  if [[ "$env" != "dev" && "$env" != "stag" && "$env" != "prod" ]]; then
    echo "Error: environment must be one of: dev, stag, prod" >&2
    exit 1
  fi

  if [[ -f "$ENV_EXAMPLE_FILE" ]]; then
    if [[ ! -f "$ENV_FILE" ]]; then
      echo "Error: .env file not found in $SCRIPT_DIR" >&2
      exit 1
    fi
    echo "Loading environment variables from .env..."
    set -a
    # shellcheck source=./.env
    source "$ENV_FILE"
    set +a
  else
    echo "Note: .env.example not found, skipping .env operations"
  fi

  echo "Setting TAG to $env..."
  export TAG="$env"
  echo "Deploying Swarm stack '$STACK_NAME' with environment '$env'..."
  docker stack deploy -c "$STACK_FILE" --with-registry-auth "$STACK_NAME"
  echo "Stack deployed."
}

function stack_remove() {
  echo "Removing Swarm stack '$STACK_NAME'..."
  docker stack rm "$STACK_NAME"
  echo "Stack removed."
}

# Main
if [[ $# -lt 1 ]]; then
  usage
  exit 1
fi

check_prerequisites

case "$1" in
up)
  compose_up "${2:-}"
  ;;
down)
  compose_down
  ;;
build-push)
  build_push "${2:-}"
  ;;
stack-deploy)
  stack_deploy "${2:-}"
  ;;
stack-remove)
  stack_remove
  ;;
remove-services)
  remove_services
  ;;
*)
  usage
  exit 1
  ;;
esac
