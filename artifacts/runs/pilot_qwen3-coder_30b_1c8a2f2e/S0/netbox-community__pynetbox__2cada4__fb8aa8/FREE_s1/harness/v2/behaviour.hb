harness Programmer version 0

workflow Programmer initial Intake {
  state Intake task cap ReadInputs
  state Localize task cap Localize prompt LocalizePrompt context LocalizeCtx
  state ReadContext task cap ReadFiles
  state Plan task cap WritePatch prompt PatchPrompt context PatchCtx strategy Direct
  state ApplyPatch task cap ApplyPatch
  state TargetedCheck task cap RunTargeted
  state Submit success
  state Failed failure
  Intake --ok--> Localize
  Localize --ok--> ReadContext
  Localize --invalid_output--> Failed
  ReadContext --ok--> Plan
  ReadContext --error--> Failed
  Plan --ok--> ApplyPatch
  Plan --invalid_output--> Failed
  ApplyPatch --ok--> TargetedCheck
  ApplyPatch --error--> Failed
  TargetedCheck --pass--> Submit
  TargetedCheck --fail--> Submit
  TargetedCheck --timeout--> Submit
  TargetedCheck --error--> Submit
}

strategy Direct kind direct
