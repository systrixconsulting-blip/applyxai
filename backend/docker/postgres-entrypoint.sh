set -eu
file=/run/secrets/postgres_password
if [ ! -f "$file" ]; then
  echo "staging secret file is missing" >&2
  exit 1
fi
pw=$(cat "$file")
case "$pw" in
  ""|REPLACE_*|applyxai|dev-secret-key-at-least-32-chars-long|dev-jwt-secret-at-least-32-chars-long)
    echo "refusing insecure staging secret" >&2
    exit 1
    ;;
  *[![:alnum:]_./:+@=-]*)
    echo "refusing insecure staging secret" >&2
    exit 1
    ;;
esac
export POSTGRES_PASSWORD="$pw"
unset pw
exec docker-entrypoint.sh postgres
