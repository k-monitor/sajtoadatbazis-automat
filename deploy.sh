cd ~/sajtoadatbazis-automat/webapp
git pull
podman-compose build          # runs while the old containers keep serving
podman-compose down
podman-compose up -d
podman image prune -f         # removes the old untagged images
