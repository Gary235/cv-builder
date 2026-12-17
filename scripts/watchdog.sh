#!/usr/bin/env bash
# Supervisor: keeps the app and its cloudflared quick tunnel alive; rewrites logs/public_url.txt on tunnel restarts.
# Only ever touches the PIDs it started itself (never pkill by name: other cloudflared tunnels may run on this host).
cd "$(dirname "$0")/.."
PORT=$(cat logs/app.port)
alive() { [ -f "logs/$1.pid" ] && kill -0 "$(cat logs/$1.pid)" 2>/dev/null; }
start_app() {
  nohup .venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port "$PORT" >> logs/app.log 2>&1 &
  echo $! > logs/app.pid; echo "$(date -Is) app started pid $!" >> logs/watchdog.log
}
start_tunnel() {
  : > logs/tunnel.log
  nohup cloudflared tunnel --no-autoupdate --url "http://localhost:$PORT" >> logs/tunnel.log 2>&1 &
  echo $! > logs/tunnel.pid; TUNNEL_SINCE=$(date +%s); FAILS=0
  for _ in $(seq 60); do
    URL=$(grep -o 'https://[a-z0-9-]*\.trycloudflare\.com' logs/tunnel.log | head -1)
    [ -n "$URL" ] && { echo "$URL" > logs/public_url.txt; echo "$(date -Is) tunnel up $URL" >> logs/watchdog.log; return; }
    sleep 1
  done
  echo "$(date -Is) tunnel gave no URL" >> logs/watchdog.log
}
TUNNEL_SINCE=0; FAILS=0
alive app || start_app
alive tunnel || start_tunnel
while true; do
  sleep 15
  alive app || { echo "$(date -Is) app died, restarting" >> logs/watchdog.log; start_app; sleep 3; }
  if ! alive tunnel; then echo "$(date -Is) tunnel died, restarting" >> logs/watchdog.log; start_tunnel; continue; fi
  # liveness of the public URL (any HTTP answer, incl. 401, means the tunnel works); grace period after start
  if [ $(( $(date +%s) - TUNNEL_SINCE )) -gt 90 ] && [ -s logs/public_url.txt ]; then
    code=$(curl -s -o /dev/null -m 10 -w '%{http_code}' "$(cat logs/public_url.txt)/" || true)
    case "$code" in 401|200) FAILS=0;; *) FAILS=$((FAILS+1));; esac
    if [ "$FAILS" -ge 3 ]; then
      echo "$(date -Is) public URL unhealthy ($code), restarting tunnel" >> logs/watchdog.log
      kill "$(cat logs/tunnel.pid)" 2>/dev/null; sleep 2; start_tunnel
    fi
  fi
done
