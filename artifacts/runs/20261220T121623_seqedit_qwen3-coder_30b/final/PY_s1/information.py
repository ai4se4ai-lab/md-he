"""Harness configuration (Information view) -- conventional representation.

Edit as ordinary Python literals.  Checked by `python -m mdahe check --conventional`
(syntax + shape) and by the harness test suite.
"""

SCHEMAS = [{'name': 'Report',
  'version': 2,
  'fields': [{'name': 'failures', 'type': 'List<Failure>', 'path': 'failures'},
             {'name': 'messages', 'type': 'Text', 'path': 'messages'}]}]

MEMORIES = []

CONTEXTS = [{'name': 'LocalizeCtx',
  'token_limit': 5000,
  'reserve': 0,
  'ranking': 'priority',
  'truncation': 'tail',
  'sources': [{'name': 'req', 'kind': 'requirement', 'field': 'text', 'priority': 3},
              {'name': 'files', 'kind': 'tool_output', 'field': 'file_list', 'priority': 5},
              {'name': 'latest',
               'kind': 'report',
               'field': 'failures',
               'priority': 2,
               'schema': 'Report'},
              {'name': 'logs',
               'kind': 'report',
               'field': 'messages',
               'priority': 0,
               'schema': 'Report'}]},
 {'name': 'PatchCtx',
  'token_limit': 2500,
  'reserve': 0,
  'ranking': 'priority',
  'truncation': 'tail',
  'sources': [{'name': 'req', 'kind': 'requirement', 'field': 'text', 'priority': 4},
              {'name': 'code', 'kind': 'tool_output', 'field': 'snippets', 'priority': 3},
              {'name': 'latest',
               'kind': 'report',
               'field': 'failures',
               'priority': 2,
               'schema': 'Report'},
              {'name': 'logs',
               'kind': 'report',
               'field': 'messages',
               'priority': 1,
               'schema': 'Report'},
              {'name': 'regression_evidence',
               'kind': 'memory',
               'field': 'passed_tests',
               'priority': 5},
              {'name': 'apply_feedback',
               'kind': 'tool_output',
               'field': 'apply_feedback',
               'priority': 8}]}]

PROMPTS = [{'name': 'LocalizePrompt',
  'role': 'programmer',
  'version': 1,
  'output': 'FileList',
  'variables': [{'name': 'requirement',
                 'type': 'Text',
                 'required': True,
                 'from': 'LocalizeCtx.req'},
                {'name': 'failures',
                 'type': 'List<Failure>',
                 'required': False,
                 'from': 'LocalizeCtx.latest'},
                {'name': 'files',
                 'type': 'List<Path>',
                 'required': False,
                 'from': 'LocalizeCtx.files'},
                {'name': 'logs', 'type': 'Text', 'required': False, 'from': 'LocalizeCtx.logs'}],
  'text': 'You maintain a Python repository. Requirement:\n'
          '{{requirement}}\n'
          '\n'
          'Currently failing tests:\n'
          '{{failures}}\n'
          '\n'
          'Repository files:\n'
          '{{files}}\n'
          '\n'
          'Test log excerpt:\n'
          '{{logs}}\n'
          '\n'
          'Return JSON {"files": [relative source paths to edit, at most 3]}. Never list files '
          'under tests/.'},
 {'name': 'PatchPrompt',
  'role': 'programmer',
  'version': 1,
  'output': 'EditBlocks',
  'variables': [{'name': 'requirement', 'type': 'Text', 'required': True, 'from': 'PatchCtx.req'},
                {'name': 'code', 'type': 'Text', 'required': True, 'from': 'PatchCtx.code'},
                {'name': 'failures',
                 'type': 'List<Failure>',
                 'required': False,
                 'from': 'PatchCtx.latest'},
                {'name': 'logs', 'type': 'Text', 'required': False, 'from': 'PatchCtx.logs'},
                {'name': 'regression_evidence',
                 'type': 'List<TestId>',
                 'required': False,
                 'from': 'PatchCtx.regression_evidence'},
                {'name': 'apply_feedback',
                 'type': 'Text',
                 'required': False,
                 'from': 'PatchCtx.apply_feedback'}],
  'text': 'You maintain a Python repository. Implement the requirement with minimal edits.\n'
          'Requirement:\n'
          '{{requirement}}\n'
          '\n'
          'Relevant source:\n'
          '{{code}}\n'
          '\n'
          'Currently failing tests:\n'
          '{{failures}}\n'
          '\n'
          'Previously passed tests (regression evidence):\n'
          '{{regression_evidence}}\n'
          '\n'
          'Test log excerpt:\n'
          '{{logs}}\n'
          '\n'
          'Apply feedback from previous patch attempt:\n'
          '{{apply_feedback}}\n'
          '\n'
          'Answer only with edit blocks of the form\n'
          'FILE: <path>\n'
          '<<<<<<< SEARCH\n'
          '<exact existing lines>\n'
          '=======\n'
          '<replacement lines>\n'
          '>>>>>>> REPLACE'}]
