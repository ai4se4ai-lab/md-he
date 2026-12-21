"""Harness configuration (Operations view) -- conventional representation.

Edit as ordinary Python literals.  Checked by `python -m mdahe check --conventional`
(syntax + shape) and by the harness test suite.
"""

BUDGET = {'llm_calls': 8,
 'tokens': 60000,
 'tool_calls': 30,
 'test_runs': 3,
 'wall_sec': 1800,
 'exhaust': 'Failed',
 'allocations': [{'phase': 'analysis', 'llm_calls': 2, 'test_runs': 0, 'reserved': False},
                 {'phase': 'repair', 'llm_calls': 4, 'test_runs': 0, 'reserved': False},
                 {'phase': 'validation', 'llm_calls': 0, 'test_runs': 2, 'reserved': True}]}

GOVERNANCE = {'permissions': ['read_repo', 'write_repo', 'exec_tests'],
 'write_scope': ['**', '!tests/**'],
 'audit': True,
 'gates': [{'name': 'SubmitGate',
            'kind': 'require_validation',
            'guard': 'Submit',
            'via': 'RegressionCheck'}]}
