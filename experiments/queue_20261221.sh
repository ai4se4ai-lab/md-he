#!/usr/bin/env bash
# GPU job queue agreed on 2026-12-21: one job at a time, each in a new run directory (nothing overwritten).
set -u
cd "$(dirname "$0")/.."
PY=.venv/bin/python
LOG=artifacts/logs
wait_pid() { while kill -0 "$1" 2>/dev/null; do sleep 60; done; }
[ -n "${WAIT_PID:-}" ] && wait_pid "$WAIT_PID"
ts() { date +%Y%m%dT%H%M%S; }
echo "[$(ts)] E2-seq v4, third editor family (devstral:24b)"
$PY -m mdahe seqedit --model devstral:24b --seeds 5 --temperature 0.3 --chains A B C > $LOG/seqedit_v4_devstral_24b_$(ts).log 2>&1
echo "[$(ts)] E2-seq v4, qwen3.8:27b, explicit RegressionAwareValidation request (D23)"
$PY -m mdahe seqedit --model qwen3.8:27b --seeds 5 --temperature 0.3 --chains A B C --rav-explicit \
    --reuse-cache artifacts/runs/20261221T062841_seqedit_qwen3.8_27b/llm_cache > $LOG/seqedit_v4_rav_explicit_qwen3.8_27b_$(ts).log 2>&1
echo "[$(ts)] SWE-CI pilot"
$PY -m mdahe run --profile pilot > $LOG/pilot_$(ts).log 2>&1
echo "[$(ts)] queue done"
