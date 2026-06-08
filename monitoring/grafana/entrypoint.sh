#!/bin/sh
set -e

# Start Grafana in background
/run.sh &
GRAFANA_PID=$!

# Wait until Grafana is ready
until wget -q -O /dev/null http://localhost:3000/api/health 2>/dev/null; do
  sleep 1
done

# Dashboards provision after alerting on first boot; reload alerts so
# __dashboardUid__ / __panelId__ annotations resolve to existing panels.
sleep 5
wget -q \
  --header="Authorization: Basic YWRtaW46YWRtaW4=" \
  --post-data="" \
  -O /dev/null \
  http://localhost:3000/api/admin/provisioning/alerting/reload \
  2>/dev/null || true

wait "$GRAFANA_PID"
