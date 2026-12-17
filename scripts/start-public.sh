#!/usr/bin/env bash
# Start the app (basic auth required) + a cloudflared quick tunnel under a watchdog, all detached. Prints the public URL.
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p logs
if [ -f logs/watchdog.pid ] && kill -0 "$(cat logs/watchdog.pid)" 2>/dev/null; then echo "already running (run scripts/stop-public.sh first)"; cat logs/public_url.txt 2>/dev/null; exit 1; fi
touch .env; chmod 600 .env
if ! grep -qE '^CV_BASIC_AUTH_PASSWORD=.+' .env; then
  sed -i '/^CV_BASIC_AUTH_PASSWORD=/d' .env
  echo "CV_BASIC_AUTH_PASSWORD=$(python3 -c 'import secrets;print(secrets.token_urlsafe(18))')" >> .env
  echo "generated a basic-auth password in .env"
fi
# leftovers from a previous run (only our own recorded PIDs)
for n in tunnel app; do [ -f logs/$n.pid ] && kill "$(cat logs/$n.pid)" 2>/dev/null || true; rm -f logs/$n.pid; done
rm -f logs/public_url.txt
python3 -c 'import socket;s=socket.socket();s.bind(("127.0.0.1",0));print(s.getsockname()[1])' > logs/app.port
nohup setsid scripts/watchdog.sh >> logs/watchdog.log 2>&1 &
echo $! > logs/watchdog.pid
for _ in $(seq 90); do [ -s logs/public_url.txt ] && break; sleep 1; done
[ -s logs/public_url.txt ] || { echo "no tunnel URL yet; see logs/tunnel.log and logs/watchdog.log"; exit 1; }
URL=$(cat logs/public_url.txt)
for _ in $(seq 30); do [ "$(curl -s -o /dev/null -w '%{http_code}' "$URL/" || true)" = 401 ] && break; sleep 2; done
echo "URL:  $URL"
echo "user: $(grep -E '^CV_BASIC_AUTH_USER=.' .env | cut -d= -f2- || echo cv)  (default 'cv')"
echo "pass: in .env (CV_BASIC_AUTH_PASSWORD)"
