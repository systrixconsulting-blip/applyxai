set -eu
file=/run/secrets/redis_password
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
umask 077
escaped=$(printf '%s' "$pw" | sed 's/\\/\\\\/g; s/"/\\"/g')
cat > /tmp/redis.conf <<EOF
appendonly yes
maxmemory 256mb
maxmemory-policy noeviction
requirepass "$escaped"
EOF
unset pw escaped
exec redis-server /tmp/redis.conf
