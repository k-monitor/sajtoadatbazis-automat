#!/bin/sh

# Local (non-container) version of start.sh. Reads webapp/ssh_tunnel.env,
# or the file given as the first argument. Only DB_SSH_HOST and PROXY_SSH_HOST
# are required here: they may be aliases from ~/.ssh/config, which then supply
# user, port and key.
ENV_FILE="${1:-$(dirname "$0")/../ssh_tunnel.env}"

# Read line by line instead of sourcing: values may contain unquoted spaces,
# which env_file accepts but sh does not.
while IFS= read -r line || [ -n "$line" ]; do
    case "$line" in ''|'#'*) continue ;; esac
    export "$line"
done < "$ENV_FILE"

: "${DB_SSH_HOST:?DB_SSH_HOST is not set in $ENV_FILE}"
: "${PROXY_SSH_HOST:?PROXY_SSH_HOST is not set in $ENV_FILE}"

COMMON_OPTS="-o StrictHostKeyChecking=no -o GatewayPorts=true"
DB_SSH_OPTS="${DB_SSH_PORT:+-p $DB_SSH_PORT} ${DB_SSH_KEY:+-i $DB_SSH_KEY} $COMMON_OPTS $DB_SSH_EXTRA_OPTS"
PROXY_SSH_OPTS="${PROXY_SSH_PORT:+-p $PROXY_SSH_PORT} ${PROXY_SSH_KEY:+-i $PROXY_SSH_KEY} $COMMON_OPTS $PROXY_SSH_EXTRA_OPTS"

# Start the SSH tunnel
ssh -N -L "9999:${DB_REMOTE_HOST:-127.0.0.1}:${DB_REMOTE_PORT:-3306}" $DB_SSH_OPTS "${DB_SSH_USER:+$DB_SSH_USER@}$DB_SSH_HOST" &

# Start the SOCKS5 proxy
ssh -D 1080 -f -C -N $PROXY_SSH_OPTS "${PROXY_SSH_USER:+$PROXY_SSH_USER@}$PROXY_SSH_HOST"
