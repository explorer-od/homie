#!/bin/sh
# The whole house on this computer, in Docker. Docker is the only thing to install.
#   tests/standins/local.sh                 set up, start the server and open the four patches
#   tests/standins/local.sh check [...]     run ./check [...] in Docker, without internet
#   tests/standins/local.sh trial PROJECT   try the engine with your Google project and sign-in.
#                                           What you type goes to Google. Invented words only.
#   tests/standins/local.sh trial-restart   restart the running trial container for recovery checks
# The key stays in ~/.homie, or in LOCAL_FOLDER if you set it. The data stays in the Docker
# volume homie_data. A second home needs both LOCAL_FOLDER and COMPOSE_PROJECT_NAME.
set -eu
cd "$(dirname "$0")/../.."

LOCAL_UID=$(id -u)
LOCAL_GID=$(id -g)
LOCAL_FOLDER=${LOCAL_FOLDER:-$HOME/.homie}
export LOCAL_UID LOCAL_GID LOCAL_FOLDER

if [ "${1:-}" = check ]; then
  shift
  LOCAL_GIT=$(cd "$(git rev-parse --git-common-dir)" && pwd)
  LOCAL_BRANCH=$(git branch --show-current)
  LOCAL_REV=$(git rev-parse HEAD)
  export LOCAL_GIT LOCAL_BRANCH LOCAL_REV
  docker compose build -q checks
  exec docker compose run --rm -T checks "$@"
fi
if [ "${1:-}" = trial-restart ]; then
  mkdir -p "$LOCAL_FOLDER"
  LOCAL_FOLDER=$(cd "$LOCAL_FOLDER" && pwd)
  COMPOSE_PROJECT_NAME="${COMPOSE_PROJECT_NAME:-homie}-trial"
  export LOCAL_FOLDER COMPOSE_PROJECT_NAME
  exec docker compose --profile trial restart trial
fi
TRIAL_PROJECT=
if [ "${1:-}" = trial ]; then
  TRIAL_PROJECT=${2:-}
  TRIAL_SIGN_IN=${TRIAL_SIGN_IN:-$HOME/.config/gcloud/application_default_credentials.json}
  if [ -z "$TRIAL_PROJECT" ]; then
    echo "say which Google project: tests/standins/local.sh trial PROJECT" >&2
    exit 2
  fi
  if [ ! -f "$TRIAL_SIGN_IN" ]; then
    echo "no Google sign-in found. Run: gcloud auth application-default login" >&2
    exit 2
  fi
  if [ -n "${TRIAL_MODEL:-}" ] && [ "$TRIAL_MODEL" != "gemini-4-hydrogen" ]; then
    if [ -z "${TRIAL_PRICE_IN:-}" ] || [ -z "${TRIAL_PRICE_OUT:-}" ]; then
      echo "changing TRIAL_MODEL requires both TRIAL_PRICE_IN and TRIAL_PRICE_OUT" >&2
      exit 2
    fi
  fi
  # Keep the trial in its own Compose project so quitting it never stops a running home.
  COMPOSE_PROJECT_NAME="${COMPOSE_PROJECT_NAME:-homie}-trial"
  export COMPOSE_PROJECT_NAME TRIAL_PROJECT TRIAL_SIGN_IN TRIAL_MODEL TRIAL_PRICE_IN TRIAL_PRICE_OUT
elif [ $# -gt 0 ]; then
  echo "unknown word $1: use nothing, check, trial PROJECT, or trial-restart" >&2
  exit 2
fi

# Made here, or Docker would make them as another user.
mkdir -p "$LOCAL_FOLDER"
LOCAL_FOLDER=$(cd "$LOCAL_FOLDER" && pwd)
chmod 700 "$LOCAL_FOLDER"

docker compose build -q server house
docker compose run --rm -T setup </dev/null

if [ -n "$TRIAL_PROJECT" ]; then
  trap 'docker compose --profile trial down --timeout 10 >/dev/null 2>&1' EXIT
  trap 'exit 130' INT TERM
  docker compose --profile trial run --rm -T trial-setup </dev/null
  if ! said=$(docker compose --profile trial up -d --force-recreate --wait trial 2>&1); then
    echo "The trial did not start:" >&2
    echo "$said" | tail -n 1 >&2
    exit 1
  fi
  code= approver= tries=0
  while { [ -z "$code" ] || [ -z "$approver" ]; } && [ $tries -lt 60 ]; do
    sleep 1
    tries=$((tries + 1))
    said=$(docker compose --profile trial logs --no-log-prefix trial)
    code=$(echo "$said" | sed -n 's/^PAIRING_CODE .*code=//p' | tail -n 1)
    approver=$(echo "$said" | sed -n 's/^APPROVER_CODE .*code=//p' | tail -n 1)
  done
  if [ -z "$code" ] || [ -z "$approver" ]; then
    echo "The trial did not start:" >&2
    docker compose --profile trial logs --no-log-prefix trial | tail -n 3 >&2
    exit 1
  fi
  set -- --url http://trial:8080 --code "$code" --approver-code "$approver"
  if [ -t 0 ]; then
    docker compose --profile trial run --rm --no-deps trial-window "$@"
  else
    docker compose --profile trial run --rm --no-deps -T trial-window "$@"
  fi
  exit
fi

# Pairing codes work once, so each start needs a new server to print new ones. The data stays.
trap 'docker compose down --timeout 10 >/dev/null 2>&1; echo "Stopped. The list is kept."' EXIT
trap 'exit 130' INT TERM
if ! said=$(docker compose up -d --force-recreate --wait server 2>&1); then
  echo "The server did not start:" >&2
  echo "$said" | tail -n 1 >&2
  docker compose logs --no-log-prefix server 2>&1 | tail -n 1 >&2
  exit 1
fi
set -- --url http://server:8080
for code in $(docker compose logs --no-log-prefix server | sed -n 's/^PAIRING_CODE .*code=//p'); do
  set -- "$@" --code "$code"
done
if [ -t 0 ]; then
  docker compose run --rm house "$@"
else
  docker compose run --rm -T house "$@"
fi
