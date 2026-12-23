tool RepoReader protocol "repo-read" version 1 adapter "repo_read_v1" timeout 30 failures [error] permissions [read_repo]

tool Patcher protocol "search-replace" version 1 adapter "search_replace_v1" timeout 30 failures [error] permissions [write_repo]

tool TestRunner protocol "pytest-json" version 2 adapter "pytest_json_v2" timeout 600 failures [timeout, error, collection_error, infra_error] permissions [exec_tests]

tool RegressionTester protocol "pytest-json" version 2 adapter "pytest_json_v2" timeout 600 failures [timeout, error, collection_error, infra_error] permissions [exec_tests]

capability ReadInputs op "read_inputs" builtin effects [] {
  out requirement : Text
  out report : Report
  out file_list : List<Path>
}

capability Localize op "localize" llm effects [] {
  in requirement : Text
  out files : List<Path>
}

capability ReadFiles op "read_files" tool uses RepoReader effects [read_repo] {
  in files : List<Path>
  out snippets : Text
}

capability WritePatch op "write_patch" llm effects [] {
  in requirement : Text
  in snippets : Text
  out edits : Edits
}

capability ApplyPatch op "apply_patch" tool uses Patcher effects [write_repo] {
  in edits : Edits
  out applied : Verdict
  out apply_feedback : Text optional
}

capability RegressionCheck op "regression_check" tool uses RegressionTester effects [exec_tests, read_memory:PassedTests] {
  in report : Report
  out regression : TestReport
}

capability RunTargeted op "run_targeted" tool uses TestRunner effects [exec_tests, read_memory:PassedTests] {
  in report : Report
  out targeted : TestReport
}

capability Restore op "restore_validated" builtin effects [restore_repo] {
  out restored : Verdict
}
