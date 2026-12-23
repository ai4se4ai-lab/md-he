"""Harness configuration (Behaviour view) -- conventional representation.

Edit as ordinary Python literals.  Checked by `python -m mdahe check --conventional`
(syntax + shape) and by the harness test suite.
"""

HARNESS = {'name': 'Programmer', 'version': 0}

WORKFLOW = {'name': 'Programmer',
 'initial': 'Intake',
 'states': [{'name': 'Intake', 'kind': 'task', 'cap': 'ReadInputs'},
            {'name': 'Localize',
             'kind': 'task',
             'cap': 'Localize',
             'prompt': 'LocalizePrompt',
             'context': 'LocalizeCtx'},
            {'name': 'ReadContext', 'kind': 'task', 'cap': 'ReadFiles'},
            {'name': 'WritePatch',
             'kind': 'task',
             'cap': 'WritePatch',
             'prompt': 'PatchPrompt',
             'context': 'PatchCtx',
             'strategy': 'Direct',
             'visits': 3},
            {'name': 'ApplyPatch', 'kind': 'task', 'cap': 'ApplyPatch', 'visits': 3},
            {'name': 'RegressionCheck', 'kind': 'task', 'cap': 'RegressionCheck'},
            {'name': 'TargetedCheck', 'kind': 'task', 'cap': 'RunTargeted'},
            {'name': 'Recover', 'kind': 'task', 'cap': 'Recover'},
            {'name': 'Submit', 'kind': 'success'},
            {'name': 'Failed', 'kind': 'failure'}],
 'transitions': [('Intake', 'ok', 'Localize'),
                 ('Localize', 'ok', 'ReadContext'),
                 ('Localize', 'invalid_output', 'Failed'),
                 ('ReadContext', 'ok', 'WritePatch'),
                 ('ReadContext', 'error', 'Failed'),
                 ('WritePatch', 'ok', 'ApplyPatch'),
                 ('WritePatch', 'invalid_output', 'Failed'),
                 ('ApplyPatch', 'ok', 'RegressionCheck'),
                 ('ApplyPatch', 'error', 'ReadContext', 3),
                 ('ApplyPatch', 'error', 'Failed'),
                 ('RegressionCheck', 'pass', 'TargetedCheck'),
                 ('RegressionCheck', 'fail', 'ReadContext', 1),
                 ('RegressionCheck', 'fail', 'TargetedCheck', 0),
                 ('RegressionCheck', 'timeout', 'TargetedCheck'),
                 ('RegressionCheck', 'error', 'TargetedCheck'),
                 ('RegressionCheck', 'collection_error', 'TargetedCheck'),
                 ('RegressionCheck', 'infra_error', 'TargetedCheck'),
                 ('TargetedCheck', 'pass', 'Submit'),
                 ('TargetedCheck', 'fail', 'Submit'),
                 ('TargetedCheck', 'timeout', 'Submit'),
                 ('TargetedCheck', 'error', 'Recover'),
                 ('TargetedCheck', 'collection_error', 'Recover'),
                 ('TargetedCheck', 'infra_error', 'Recover'),
                 ('Recover', 'ok', 'Failed'),
                 ('Recover', 'error', 'Failed')]}

STRATEGIES = [{'name': 'Direct', 'kind': 'direct', 'candidates': 1, 'selection': 'first'}]

DECISIONS = []
