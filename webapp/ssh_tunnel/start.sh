#!/bin/sh

# Connection settings come from the environment, see ssh_tunnel.env.example.
# The MySQL tunnel (DB_SSH_*) and the SOCKS5 proxy (PROXY_SSH_*) are set separately.
: "${DB_SSH_HOST:?DB_SSH_HOST is not set, see ssh_tunnel.env.example}"
: "${DB_SSH_USER:?DB_SSH_USER is not set, see ssh_tunnel.env.example}"
: "${DB_SSH_HOST_KEY:?DB_SSH_HOST_KEY is not set, see ssh_tunnel.env.example}"
: "${PROXY_SSH_HOST:?PROXY_SSH_HOST is not set, see ssh_tunnel.env.example}"
: "${PROXY_SSH_USER:?PROXY_SSH_USER is not set, see ssh_tunnel.env.example}"
: "${PROXY_SSH_HOST_KEY:?PROXY_SSH_HOST_KEY is not set, see ssh_tunnel.env.example}"
DB_SSH_PORT="${DB_SSH_PORT:-22}"
DB_SSH_KEY="${DB_SSH_KEY:-/secrets/autokmdb_key}"
DB_REMOTE_HOST="${DB_REMOTE_HOST:-127.0.0.1}"
DB_REMOTE_PORT="${DB_REMOTE_PORT:-3306}"
PROXY_SSH_PORT="${PROXY_SSH_PORT:-22}"
PROXY_SSH_KEY="${PROXY_SSH_KEY:-/secrets/autokmdb_key}"

# Pin the servers' host keys. known_hosts uses the [host]:port form for non-22 ports.
known_host_line() { # HOST PORT KEY
    if [ "$2" = 22 ]; then
        echo "$1 $3"
    else
        echo "[$1]:$2 $3"
    fi
}
{
    known_host_line "$DB_SSH_HOST" "$DB_SSH_PORT" "$DB_SSH_HOST_KEY"
    known_host_line "$PROXY_SSH_HOST" "$PROXY_SSH_PORT" "$PROXY_SSH_HOST_KEY"
} > /etc/ssh/ssh_known_hosts

# GatewayPorts=yes is required so the forwards listen on all interfaces of the
# container, otherwise Docker port publishing / other containers can't reach them.
COMMON_OPTS="-o BatchMode=yes \
    -o StrictHostKeyChecking=yes \
    -o GatewayPorts=yes \
    -o ExitOnForwardFailure=yes \
    -o ServerAliveInterval=30 \
    -o ServerAliveCountMax=3"
DB_SSH_OPTS="-p $DB_SSH_PORT -i $DB_SSH_KEY $COMMON_OPTS $DB_SSH_EXTRA_OPTS"
PROXY_SSH_OPTS="-p $PROXY_SSH_PORT -i $PROXY_SSH_KEY $COMMON_OPTS $PROXY_SSH_EXTRA_OPTS"

# Start the SSH tunnel with auto-restart
while true; do
    echo "Starting SSH tunnel..."
    ssh -N -L "9999:$DB_REMOTE_HOST:$DB_REMOTE_PORT" $DB_SSH_OPTS "$DB_SSH_USER@$DB_SSH_HOST"
    echo "SSH tunnel disconnected, restarting in 5 seconds..."
    sleep 5
done &

# Start the SOCKS5 proxy with auto-restart
while true; do
    echo "Starting SOCKS5 proxy..."
    ssh -D 1080 -C -N $PROXY_SSH_OPTS "$PROXY_SSH_USER@$PROXY_SSH_HOST"
    echo "SOCKS5 proxy disconnected, restarting in 5 seconds..."
    sleep 5
done &

# Keep the container running
tail -f /dev/null
