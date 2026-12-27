#!/bin/sh
# The whole house on this computer, in Docker. Docker is the only thing to install.
#   tests/standins/local.sh                 set up, start the server and open the four patches
#   tests/standins/local.sh check [...]     run ./check [...] in Docker, without internet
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
if [ $# -gt 0 ]; then
  echo "unknown word $1: use nothing, or check" >&2
  exit 2
fi

# Made here, or Docker would make them as another user.
mkdir -p "$LOCAL_FOLDER"
LOCAL_FOLDER=$(cd "$LOCAL_FOLDER" && pwd)
chmod 700 "$LOCAL_FOLDER"

docker compose build -q server house
docker compose run --rm -T setup </dev/null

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
