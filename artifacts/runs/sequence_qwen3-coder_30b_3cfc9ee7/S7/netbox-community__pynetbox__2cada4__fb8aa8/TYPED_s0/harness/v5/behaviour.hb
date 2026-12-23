harness Programmer version 5

workflow Programmer initial Intake {
  state Intake task cap ReadInputs
  state Localize task cap Localize prompt LocalizePrompt context LocalizeCtx
  state ReadContext task cap ReadFiles
  state WritePatch task cap WritePatch prompt PatchPrompt context PatchCtx strategy PlanReview
  state ApplyPatch task cap ApplyPatch
  state TargetedCheck task cap RunTargeted
  state Submit success
  state Failed failure
  state ReadTests task cap ReadTests visits 3
  Intake --ok--> Localize
  Localize --ok--> ReadContext
  Localize --invalid_output--> Failed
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
  ReadContext --ok--> ReadTests
  ReadTests --error--> WritePatch
  ReadTests --ok--> WritePatch
}

strategy Direct kind direct

strategy PlanReview kind plan_review
