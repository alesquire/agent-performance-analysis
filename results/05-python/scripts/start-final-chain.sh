#!/usr/bin/env bash
# Started by chain-after-affinity.ps1 once the affinity is set: waits for a running gate check (bench-gate), then
# starts gate -> final as the systemd unit bench-campaign. Run as root inside WSL.
S=/mnt/d/Puzzle/jfr/JFR/results/05-python/scripts
sed -i 's/\r$//' $S/*.sh $S/*.env $S/*.py $S/*.js $S/max_rps
while systemctl is-active -q bench-gate; do sleep 10; done
systemctl is-active -q wsl-keepalive || systemd-run -q --unit=wsl-keepalive sleep infinity
systemctl reset-failed bench-campaign 2>/dev/null
systemd-run -q --unit=bench-campaign -p WorkingDirectory=/opt/perf bash $S/gate-then-final.sh
sleep 2
echo "bench-campaign: $(systemctl is-active bench-campaign) at $(date '+%F %T')"
