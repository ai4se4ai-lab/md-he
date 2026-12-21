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
             'strategy': 'Direct'},
            {'name': 'ApplyPatch', 'kind': 'task', 'cap': 'ApplyPatch'},
            {'name': 'RegressionCheck', 'kind': 'task', 'cap': 'RegressionCheck'},
            {'name': 'TargetedCheck', 'kind': 'task', 'cap': 'RunTargeted'},
            {'name': 'Recover', 'kind': 'task', 'cap': 'RestoreValidated'},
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
                 ('ApplyPatch', 'collection_error', 'ReadContext', 3),
                 ('ApplyPatch', 'infra_error', 'ReadContext', 3),
                 ('RegressionCheck', 'pass', 'TargetedCheck'),
                 ('RegressionCheck', 'fail', 'ReadContext'),
                 ('RegressionCheck', 'timeout', 'Submit'),
                 ('RegressionCheck', 'error', 'Recover'),
                 ('RegressionCheck', 'collection_error', 'Recover'),
                 ('RegressionCheck', 'infra_error', 'Recover'),
                 ('TargetedCheck', 'pass', 'Submit'),
                 ('TargetedCheck', 'fail', 'Submit'),
                 ('TargetedCheck', 'timeout', 'Submit'),
                 ('TargetedCheck', 'error', 'Recover'),
                 ('TargetedCheck', 'collection_error', 'Recover'),
                 ('TargetedCheck', 'infra_error', 'Recover'),
                 ('Recover', 'ok', 'Failed')]}

STRATEGIES = [{'name': 'Direct', 'kind': 'direct', 'candidates': 1, 'selection': 'first'}]

DECISIONS = []
