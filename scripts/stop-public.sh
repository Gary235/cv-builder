#!/usr/bin/env bash
# Stops only the processes recorded in logs/*.pid (watchdog first so it cannot restart anything).
cd "$(dirname "$0")/.."
for n in watchdog tunnel app; do
  [ -f logs/$n.pid ] && kill "$(cat logs/$n.pid)" 2>/dev/null && echo "stopped $n"
  rm -f logs/$n.pid
done
rm -f logs/public_url.txt
