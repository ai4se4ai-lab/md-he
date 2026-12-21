tool Writer protocol "search-replace" version 1 adapter "search_replace_v1" timeout 30 failures [error] permissions [write_repo]

tool Checker protocol "pytest-json" version 2 adapter "pytest_json_v2" timeout 600 failures [timeout, error, collection_error, infra_error] permissions [exec_tests]

capability LoadInputs op "read_inputs" builtin effects [] {
  out requirement : Text
  out report : Log
  out file_list : List<Path>
}

capability Draft op "write_patch" llm effects [] {
  in requirement : Text
  out edits : Edits
}

capability Store op "apply_patch" tool uses Writer effects [write_repo] {
  in edits : Edits
  out applied : Verdict
  out store_feedback : Text optional
  out apply_feedback : Text optional
}

capability ReadContext op "read_context" builtin effects [] {
  out requirement : Text
  out report : Log
  out file_list : List<Path>
  out apply_feedback : Text optional
}

capability RegressionCheck op "regression_check" tool uses Checker effects [exec_tests, read_memory:SeenItems] {
  in report : Log
  out audited : TestReport
}

capability Audit op "run_targeted" tool uses Checker effects [exec_tests, read_memory:SeenItems] {
  in report : Log
  out audited : TestReport
}

capability Cleanup op "restore_validated" builtin effects [restore_repo] {
  out restored : Verdict
}
