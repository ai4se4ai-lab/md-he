"""Harness configuration (Behaviour view) -- conventional representation.

Edit as ordinary Python literals.  Checked by `python -m mdahe check --conventional`
(syntax + shape) and by the harness test suite.
"""

HARNESS = {'name': 'Programmer', 'version': 2}

WORKFLOW = {'name': 'Programmer',
 'initial': 'Intake',
 'states': [{'name': 'Intake', 'kind': 'task', 'cap': 'ReadInputs'},
            {'name': 'Localize',
             'kind': 'task',
             'cap': 'Localize',
             'prompt': 'LocalizePrompt',
             'context': 'LocalizeCtx'},
            {'name': 'ReadContext', 'kind': 'task', 'cap': 'ReadFiles', 'visits': 3},
            {'name': 'WritePatch',
             'kind': 'task',
             'cap': 'WritePatch',
             'prompt': 'PatchPrompt',
             'context': 'PatchCtx',
             'strategy': 'Direct',
             'visits': 3},
            {'name': 'ApplyPatch', 'kind': 'task', 'cap': 'ApplyPatch', 'visits': 3},
            {'name': 'TargetedCheck', 'kind': 'task', 'cap': 'RunTargeted'},
            {'name': 'Submit', 'kind': 'success'},
            {'name': 'Failed', 'kind': 'failure'},
            {'name': 'RegressionCheck', 'kind': 'task', 'cap': 'RegressionCheck', 'visits': 3}],
 'transitions': [('Intake', 'ok', 'Localize'),
                 ('Localize', 'ok', 'ReadContext'),
                 ('Localize', 'invalid_output', 'Failed'),
                 ('ReadContext', 'ok', 'WritePatch'),
                 ('ReadContext', 'error', 'Failed'),
                 ('WritePatch', 'ok', 'ApplyPatch'),
                 ('WritePatch', 'invalid_output', 'Failed'),
                 ('ApplyPatch', 'error', 'Failed'),
                 ('TargetedCheck', 'pass', 'Submit'),
                 ('TargetedCheck', 'fail', 'Submit'),
                 ('TargetedCheck', 'timeout', 'Submit'),
                 ('TargetedCheck', 'error', 'Submit'),
                 ('ApplyPatch', 'ok', 'RegressionCheck'),
                 ('RegressionCheck', 'pass', 'TargetedCheck'),
                 ('RegressionCheck', 'fail', 'ReadContext', 1),
                 ('RegressionCheck', 'fail', 'TargetedCheck'),
                 ('RegressionCheck', 'timeout', 'TargetedCheck'),
                 ('RegressionCheck', 'error', 'TargetedCheck')]}

STRATEGIES = [{'name': 'Direct', 'kind': 'direct', 'candidates': 1, 'selection': 'first'}]

DECISIONS = []
