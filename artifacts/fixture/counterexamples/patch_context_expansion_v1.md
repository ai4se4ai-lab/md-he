# Counterexample: PatchContextExpansion v1 (statically valid, harmful)
Run: artifacts/runs/smoke_qwen3-coder_30b_70e9c41b/S0/eliben__pycparser__7f6b34__6ba954/FIXED_s0, epoch 2.
v1 set PatchCtx.code priority 5 above PatchCtx.req priority 4. Trace detail of WritePatch:
displaced ['req', 'latest', 'logs'], truncated ['code'], context_tokens 8000 — the requirement was displaced.
The verifier passes v1: ranking is a semantic choice outside the declared-structure checks.
