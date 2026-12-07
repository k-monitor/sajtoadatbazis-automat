#!/bin/sh

# Local (non-container) version of start.sh. Reads webapp/ssh_tunnel.env,
# or the file given as the first argument. Only SSH_HOST is required here:
# it may be an alias from ~/.ssh/config, which then supplies user, port and key.
ENV_FILE="${1:-$(dirname "$0")/../ssh_tunnel.env}"

# Read line by line instead of sourcing: values may contain unquoted spaces,
# which env_file accepts but sh does not.
while IFS= read -r line || [ -n "$line" ]; do
    case "$line" in ''|'#'*) continue ;; esac
    export "$line"
done < "$ENV_FILE"

: "${SSH_HOST:?SSH_HOST is not set in $ENV_FILE}"

SSH_OPTS="${SSH_PORT:+-p $SSH_PORT} ${SSH_KEY:+-i $SSH_KEY} \
    -o StrictHostKeyChecking=no \
    -o GatewayPorts=true \
    $SSH_EXTRA_OPTS"
SSH_TARGET="${SSH_USER:+$SSH_USER@}$SSH_HOST"

# Start the SSH tunnel
ssh -N -L "9999:${DB_REMOTE_HOST:-127.0.0.1}:${DB_REMOTE_PORT:-3306}" $SSH_OPTS "$SSH_TARGET" &

# Start the SOCKS5 proxy
ssh -D 1080 -f -C -N $SSH_OPTS "$SSH_TARGET"
