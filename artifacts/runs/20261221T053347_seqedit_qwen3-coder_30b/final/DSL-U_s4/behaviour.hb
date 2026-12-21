harness Example version 0

workflow Example initial Start {
  state Start task cap LoadInputs
  state Draft task cap Draft prompt DraftPrompt context DraftCtx strategy Single visits 2
  state Store task cap Store visits 2
  state Audit task cap Audit visits 2
  state Cleanup task cap Cleanup
  state Done success
  state Abort failure
  state ReadContext task cap Draft prompt DraftPrompt context PatchCtx strategy Single visits 3
  state Recover task cap Cleanup
  Start --ok--> Draft
  Draft --ok--> Store
  Draft --invalid_output--> Abort
  Store --ok--> Audit
  Store --error--> ReadContext priority 1
  Store --error--> Abort
  ReadContext --ok--> Draft
  ReadContext --max_visits--> Abort
  Audit --pass--> Done
  Audit --fail--> Draft priority 1
  Audit --fail--> Done
  Audit --timeout--> Done
  Audit --collection_error--> Recover
  Audit --infra_error--> Recover
  Audit --error--> Cleanup
  Cleanup --ok--> Abort
  Recover --ok--> Abort
}

strategy Single kind direct
