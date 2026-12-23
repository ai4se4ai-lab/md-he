harness Programmer version 6

workflow Programmer initial Intake {
  state Intake task cap ReadInputs
  state Localize task cap Localize prompt LocalizePrompt context LocalizeCtx
  state ReadContext task cap ReadFiles
  state WritePatch task cap WritePatch prompt PatchPrompt context PatchCtx strategy Direct visits 3
  state ApplyPatch task cap ApplyPatch visits 3
  state TargetedCheck task cap RunTargeted
  state Submit success
  state Failed failure
  state RegressionCheck task cap RegressionCheck visits 3
  state Recover task cap Recover
  Intake --ok--> Localize
  Localize --ok--> ReadContext
  Localize --invalid_output--> Failed
  ReadContext --ok--> WritePatch
  ReadContext --error--> Failed
  WritePatch --ok--> ApplyPatch
  WritePatch --invalid_output--> Failed
  ApplyPatch --ok--> TargetedCheck
  ApplyPatch --error--> Failed
  TargetedCheck --pass--> Submit
  TargetedCheck --fail--> Submit
  TargetedCheck --timeout--> Submit
  TargetedCheck --error--> Submit
  TargetedCheck --collection_error--> Submit
  TargetedCheck --infra_error--> Submit
  ApplyPatch --ok--> RegressionCheck
  RegressionCheck --pass--> TargetedCheck
  RegressionCheck --fail--> ReadContext priority 1
  RegressionCheck --fail--> TargetedCheck
  RegressionCheck --timeout--> TargetedCheck
  RegressionCheck --error--> TargetedCheck
  RegressionCheck --collection_error--> TargetedCheck
  RegressionCheck --infra_error--> TargetedCheck
  TargetedCheck --error--> Recover
  RegressionCheck --error--> Recover
  Recover --ok--> Submit
  Recover --error--> Failed
  ApplyPatch --error--> ReadContext priority 1
}

strategy Direct kind direct
