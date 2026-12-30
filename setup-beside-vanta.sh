#!/usr/bin/env bash
# Runs Ironwater on a VM where VANTA's Docker stack already owns ports 80 and 443.
# Ironwater gets its own container with no public port, and VANTA's Caddy serves
# it over https on a second hostname.
#
#   sudo bash setup-beside-vanta.sh                    ironwater.<vm-ip>.sslip.io
#   sudo bash setup-beside-vanta.sh play.example.me   your own DNS name
#
# Run it again after updating Ironwater, and after every VANTA rebuild.
set -euo pipefail
cd "$(dirname "$0")"
fail() { echo "ERROR: $*" >&2; exit 1; }
[ "$(id -u)" = 0 ] || fail "Run with sudo."
command -v docker >/dev/null || fail "Docker is not installed."

WEB="$(docker ps -q --filter publish=443 | head -n1)"
[ -n "$WEB" ] || fail "No running container is using port 443. Is VANTA up?"
docker exec "$WEB" caddy version >/dev/null 2>&1 || fail "The container on port 443 is not Caddy."

SAVED=/etc/ironwater.domain
DOMAIN="${1:-}"
[ -n "$DOMAIN" ] || DOMAIN="$(cat "$SAVED" 2>/dev/null || true)"
if [ -z "$DOMAIN" ]; then
  IP="$(curl -4 -fsS https://ifconfig.me)" || fail "Could not find the public IP."
  DOMAIN="ironwater.${IP//./-}.sslip.io"
fi
[[ "$DOMAIN" =~ ^[A-Za-z0-9.-]+$ ]] || fail "'$DOMAIN' is not a hostname."

docker build -t ironwater .
docker network inspect ironwater >/dev/null 2>&1 || docker network create ironwater >/dev/null
docker rm -f ironwater >/dev/null 2>&1 || true
docker run -d --name ironwater --network ironwater --restart unless-stopped \
  -v ironwater-saves:/app/saves --memory 768m --cpu-shares 512 --cap-drop ALL --security-opt no-new-privileges ironwater >/dev/null
docker network connect ironwater "$WEB" 2>/dev/null || true

# Add our site to Caddy's config, and check it before touching the live one.
TMP="$(mktemp)"; trap 'rm -f "$TMP" "$TMP.old"' EXIT
docker exec "$WEB" cat /etc/caddy/Caddyfile > "$TMP.old"
sed '/^# ironwater begin$/,/^# ironwater end$/d' "$TMP.old" > "$TMP"
printf '# ironwater begin\n%s {\n\treverse_proxy ironwater:3000\n}\n# ironwater end\n' "$DOMAIN" >> "$TMP"
chmod 644 "$TMP" "$TMP.old"
docker cp "$TMP" "$WEB:/tmp/Caddyfile.new"
docker exec "$WEB" caddy validate --adapter caddyfile --config /tmp/Caddyfile.new >/dev/null 2>&1 \
  || fail "The new Caddy config is invalid. VANTA was not changed."
docker cp "$TMP" "$WEB:/etc/caddy/Caddyfile"
if ! docker exec "$WEB" caddy reload --adapter caddyfile --config /etc/caddy/Caddyfile; then
  docker cp "$TMP.old" "$WEB:/etc/caddy/Caddyfile"
  fail "Caddy refused the reload. The old config is back."
fi
echo "$DOMAIN" > "$SAVED"
echo "Ironwater: https://$DOMAIN  (the certificate can take a minute)"
