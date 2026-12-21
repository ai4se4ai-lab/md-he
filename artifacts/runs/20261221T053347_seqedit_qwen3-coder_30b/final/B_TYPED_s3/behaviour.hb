harness Programmer version 3

workflow Programmer initial Intake {
  state Intake task cap ReadInputs
  state Localize task cap Localize prompt LocalizePrompt context LocalizeCtx
  state ReadContext task cap ReadFiles
  state WritePatch task cap WritePatch prompt PatchPrompt context PatchCtx strategy Direct
  state ApplyPatch task cap ApplyPatch
  state TargetedCheck task cap RunTargeted
  state Submit success
  state Failed failure
  state Recover task cap Restore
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
  TargetedCheck --error--> Recover
  Recover --ok--> Submit
  TargetedCheck --collection_error--> Submit
  TargetedCheck --infra_error--> Submit
  TargetedCheck --collection_error--> Recover
  TargetedCheck --infra_error--> Recover
}

strategy Direct kind direct
