#!/bin/sh
# Run in an isolated disposable container with a loopback interface only.
set -eu

gate() {
    python -I gate.py "$1"
}

public_status() {
    curl --silent --show-error --max-time 3 --noproxy '*' --output /dev/null \
        --write-out '%{http_code}' --cacert "$cert/fullchain.pem" \
        --resolve codex.example.com:443:127.0.0.1 "https://codex.example.com$1"
}

cert=/etc/letsencrypt/live/codex.example.com
mkdir -p "$cert" /srv/gate-test/health /srv/gate-test/internal/drain
install -d -m 0755 /var/lib/codex-lb-gate
openssl req -x509 -newkey rsa:2048 -nodes -days 1 -subj /CN=codex.example.com \
    -addext 'subjectAltName=DNS:codex.example.com' \
    -keyout "$cert/privkey.pem" -out "$cert/fullchain.pem"

# Give the upstream real resources at both paths so a public 404 must come from Nginx.
echo ready > /srv/gate-test/health/ready
echo private > /srv/gate-test/internal/drain/status
python -I -m http.server 2455 --bind 127.0.0.1 --directory /srv/gate-test &
curl --silent --show-error --fail --max-time 2 --retry-connrefused --retry 3 \
    http://127.0.0.1:2455/internal/drain/status
printf 'events {}\nhttp { include /check/nginx.conf; }\n' > /check/server.conf
nginx -t -c /check/server.conf
nginx -c /check/server.conf

# A missing marker and a fresh installation both fail closed.
test "$(public_status /health/ready)" = 503
gate init
test "$(gate check)" = closed
test "$(public_status /health/ready)" = 503
gate unfence
test "$(gate check)" = open
test "$(public_status /health/ready)" = 200
test "$(public_status /internal)" = 404
test "$(public_status /internal/drain/status)" = 404
gate fence
test "$(gate check)" = closed
test "$(public_status /health/ready)" = 503
if gate fence; then
    echo 'An existing maintenance window was taken over' >&2
    exit 1
fi
gate unfence
test "$(public_status /health/ready)" = 200
