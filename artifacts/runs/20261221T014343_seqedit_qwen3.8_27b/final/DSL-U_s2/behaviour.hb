harness Programmer version 0

workflow Programmer initial Intake {
  state Intake task cap ReadInputs
  state Localize task cap Localize prompt LocalizePrompt context LocalizeCtx
  state ReadContext task cap ReadFiles
  state WritePatch task cap WritePatch prompt PatchPrompt context PatchCtx strategy Direct
  state ApplyPatch task cap ApplyPatch
  state RegressionCheck task cap RegressionCheck visits 3
  state TargetedCheck task cap RunTargeted
  state Recover task cap Recover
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
  ApplyPatch --error--> ReadContext priority 1
  ApplyPatch --error--> Failed
  RegressionCheck --pass--> TargetedCheck
  RegressionCheck --fail--> ReadContext
  RegressionCheck --timeout--> Failed
  RegressionCheck --error--> Recover
  RegressionCheck --collection_error--> Failed
  RegressionCheck --infra_error--> Failed
  TargetedCheck --pass--> Submit
  TargetedCheck --fail--> Submit
  TargetedCheck --timeout--> Submit
  TargetedCheck --error--> Recover
  TargetedCheck --collection_error--> Submit
  TargetedCheck --infra_error--> Submit
  Recover --ok--> Failed
  Recover --error--> Failed
}

strategy Direct kind direct
