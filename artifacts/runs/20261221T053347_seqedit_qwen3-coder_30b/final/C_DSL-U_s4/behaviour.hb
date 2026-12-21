harness Example version 0

workflow Example initial Start {
  state Start task cap LoadInputs
  state Draft task cap Draft prompt DraftPrompt context DraftCtx strategy Single visits 2
  state Store task cap Store visits 2
  state RegressionCheck task cap RegressionCheck visits 3
  state Audit task cap Audit visits 2
  state ReadContext task cap Draft prompt DraftPrompt context PatchCtx strategy Single visits 1
  state Recover task cap Cleanup
  state Cleanup task cap Cleanup
  state Done success
  state Abort failure
  Start --ok--> Draft
  Draft --ok--> Store
  Draft --invalid_output--> Abort
  Store --ok--> RegressionCheck
  Store --error--> ReadContext priority 1
  ReadContext --ok--> Draft
  ReadContext --error--> Abort
  Store --error--> Abort
  RegressionCheck --pass--> Audit
  RegressionCheck --fail--> Draft priority 1
  RegressionCheck --error--> Recover
  Audit --pass--> Done
  Audit --fail--> Draft priority 1
  Audit --fail--> Done
  Audit --timeout--> Done
  Audit --collection_error--> Done
  Audit --infra_error--> Done
  Audit --error--> Cleanup
  Recover --ok--> Abort
  Cleanup --ok--> Abort
}

strategy Single kind direct
