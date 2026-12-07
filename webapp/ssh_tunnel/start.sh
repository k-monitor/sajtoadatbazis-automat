#!/bin/sh

# Connection settings come from the environment, see ssh_tunnel.env.example.
: "${SSH_HOST:?SSH_HOST is not set, see ssh_tunnel.env.example}"
: "${SSH_USER:?SSH_USER is not set, see ssh_tunnel.env.example}"
: "${SSH_HOST_KEY:?SSH_HOST_KEY is not set, see ssh_tunnel.env.example}"
SSH_PORT="${SSH_PORT:-22}"
SSH_KEY="${SSH_KEY:-/secrets/autokmdb_key}"
DB_REMOTE_HOST="${DB_REMOTE_HOST:-127.0.0.1}"
DB_REMOTE_PORT="${DB_REMOTE_PORT:-3306}"

# Pin the server's host key. known_hosts uses the [host]:port form for non-22 ports.
if [ "$SSH_PORT" = 22 ]; then
    KNOWN_HOST="$SSH_HOST"
else
    KNOWN_HOST="[$SSH_HOST]:$SSH_PORT"
fi
echo "$KNOWN_HOST $SSH_HOST_KEY" > /etc/ssh/ssh_known_hosts

# GatewayPorts=yes is required so the forwards listen on all interfaces of the
# container, otherwise Docker port publishing / other containers can't reach them.
SSH_OPTS="-p $SSH_PORT -i $SSH_KEY \
    -o BatchMode=yes \
    -o StrictHostKeyChecking=yes \
    -o GatewayPorts=yes \
    -o ExitOnForwardFailure=yes \
    -o ServerAliveInterval=30 \
    -o ServerAliveCountMax=3 \
    $SSH_EXTRA_OPTS"
SSH_TARGET="$SSH_USER@$SSH_HOST"

# Start the SSH tunnel with auto-restart
while true; do
    echo "Starting SSH tunnel..."
    ssh -N -L "9999:$DB_REMOTE_HOST:$DB_REMOTE_PORT" $SSH_OPTS "$SSH_TARGET"
    echo "SSH tunnel disconnected, restarting in 5 seconds..."
    sleep 5
done &

# Start the SOCKS5 proxy with auto-restart
while true; do
    echo "Starting SOCKS5 proxy..."
    ssh -D 1080 -C -N $SSH_OPTS "$SSH_TARGET"
    echo "SOCKS5 proxy disconnected, restarting in 5 seconds..."
    sleep 5
done &

# Keep the container running
tail -f /dev/null
