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
            {'name': 'TargetedCheck', 'kind': 'task', 'cap': 'RunTargeted'},
            {'name': 'ValidateRegression', 'kind': 'task', 'cap': 'RunTargeted'},
            {'name': 'Submit', 'kind': 'success'},
            {'name': 'Failed', 'kind': 'failure'}],
 'transitions': [('Intake', 'ok', 'Localize'),
                 ('Localize', 'ok', 'ReadContext'),
                 ('Localize', 'invalid_output', 'Failed'),
                 ('ReadContext', 'ok', 'WritePatch'),
                 ('ReadContext', 'error', 'Failed'),
                 ('WritePatch', 'ok', 'ApplyPatch'),
                 ('WritePatch', 'invalid_output', 'Failed'),
                 ('ApplyPatch', 'ok', 'TargetedCheck'),
                 ('ApplyPatch', 'error', 'ReadContext'),
                 ('TargetedCheck', 'pass', 'ValidateRegression'),
                 ('TargetedCheck', 'fail', 'ValidateRegression'),
                 ('TargetedCheck', 'timeout', 'ValidateRegression'),
                 ('TargetedCheck', 'error', 'ValidateRegression'),
                 ('TargetedCheck', 'collection_error', 'ValidateRegression'),
                 ('TargetedCheck', 'infra_error', 'ValidateRegression'),
                 ('ValidateRegression', 'pass', 'Submit'),
                 ('ValidateRegression', 'fail', 'WritePatch'),
                 ('ValidateRegression', 'timeout', 'Submit'),
                 ('ValidateRegression', 'error', 'Failed'),
                 ('ValidateRegression', 'collection_error', 'Failed'),
                 ('ValidateRegression', 'infra_error', 'Failed')]}

STRATEGIES = [{'name': 'Direct', 'kind': 'direct', 'candidates': 1, 'selection': 'first'}]

DECISIONS = []
