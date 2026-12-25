harness Programmer version 0

workflow Programmer initial Intake {
  state Intake task cap ReadInputs
  state Localize task cap Localize prompt LocalizePrompt context LocalizeCtx
  state ReadContext task cap ReadFiles visits 3
  state WritePatch task cap WritePatch prompt PatchPrompt context PatchCtx strategy Direct visits 3
  state ApplyPatch task cap ApplyPatch visits 3
  state TargetedCheck task cap RunTargeted
  state Submit success
  state Failed failure
  state RegressionCheck task cap RegressionCheck visits 3
  state Recover task cap RestoreValidated
  state ReadTests task cap ReadTests visits 3
  Intake --ok--> Localize
  Localize --ok--> ReadContext
  Localize --invalid_output--> Failed
  ReadContext --error--> Failed
  WritePatch --ok--> ApplyPatch
  WritePatch --invalid_output--> Failed
  ApplyPatch --error--> Failed
  TargetedCheck --pass--> Submit
  TargetedCheck --fail--> Submit
  TargetedCheck --timeout--> Submit
  ApplyPatch --ok--> RegressionCheck
  RegressionCheck --pass--> TargetedCheck
  RegressionCheck --fail--> ReadContext priority 1
  RegressionCheck --fail--> TargetedCheck
  RegressionCheck --timeout--> TargetedCheck
  ApplyPatch --error--> ReadContext priority 1
  Recover --ok--> Failed
  RegressionCheck --error--> Recover
  TargetedCheck --error--> Recover
  ReadContext --ok--> ReadTests
  ReadTests --ok--> WritePatch
  ReadTests --error--> WritePatch
}

strategy Direct kind direct
