harness Programmer version 0

workflow Programmer initial Intake {
  state Intake task cap ReadInputs
  state Localize task cap Localize prompt LocalizePrompt context LocalizeCtx
  state ReadContext task cap ReadFiles
  state WritePatch task cap WritePatch prompt PatchPrompt context PatchCtx strategy Direct
  state ApplyPatch task cap ApplyPatch
  state RegressionCheck task cap RegressionCheck
  state TargetedCheck task cap RunTargeted
  state Recover task cap Restore
  state Submit success
  state Failed failure
  Intake --ok--> Localize
  Localize --ok--> ReadContext
  Localize --invalid_output--> Failed
  ReadContext --ok--> WritePatch
  ReadContext --error--> Failed
  WritePatch --ok--> ApplyPatch
  WritePatch --invalid_output--> Failed
  ApplyPatch --ok--> RegressionCheck
  ApplyPatch --error--> ReadContext priority 3
  ApplyPatch --error--> Failed
  RegressionCheck --pass--> TargetedCheck
  RegressionCheck --fail--> WritePatch priority 3
  RegressionCheck --fail--> ReadContext
  TargetedCheck --pass--> Submit
  TargetedCheck --fail--> Submit
  TargetedCheck --timeout--> Submit
  TargetedCheck --error--> Recover
  TargetedCheck --collection_error--> Recover
  TargetedCheck --infra_error--> Recover
  Recover --ok--> Submit
  Recover --error--> Failed
}

strategy Direct kind direct
