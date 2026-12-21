harness Programmer version 0

workflow Programmer initial Intake {
  state Intake task cap ReadInputs
  state Localize task cap Localize prompt LocalizePrompt context LocalizeCtx
  state ReadContext task cap ReadFiles
  state WritePatch task cap WritePatch prompt PatchPrompt context PatchCtx strategy Direct
  state ApplyPatch task cap ApplyPatch
  state TargetedCheck task cap RunTargeted
  state RetryWritePatch task cap WritePatch prompt PatchPrompt context PatchCtx strategy Direct
  state RetryReadContext task cap ReadFiles
  state Submit success
  state Failed failure
  Intake --ok--> Localize
  Localize --ok--> ReadContext
  Localize --invalid_output--> Failed
  ReadContext --ok--> WritePatch
  ReadContext --error--> Failed
  WritePatch --ok--> ApplyPatch
  WritePatch --invalid_output--> RetryWritePatch
  RetryWritePatch --ok--> ApplyPatch
  RetryWritePatch --invalid_output--> Failed
  ApplyPatch --ok--> TargetedCheck
  ApplyPatch --error--> RetryReadContext
  RetryReadContext --ok--> WritePatch
  RetryReadContext --error--> Failed
  TargetedCheck --pass--> Submit
  TargetedCheck --fail--> Submit
  TargetedCheck --timeout--> Submit
  TargetedCheck --error--> Submit
  TargetedCheck --collection_error--> Submit
  TargetedCheck --infra_error--> Submit
}

strategy Direct kind direct
