set -eu
file=/run/secrets/redis_password
if [ ! -f "$file" ]; then
  echo "staging secret file is missing" >&2
  exit 1
fi
pw=$(cat "$file")
REDISCLI_AUTH=$pw redis-cli --no-auth-warning ping | grep -qx PONG
