from copy import deepcopy
from itertools import product
import json
from pathlib import Path
import subprocess
import sys
from types import ModuleType

from opendirector.domain.creation.commands import (
    CommandReceipt, command_fingerprint, has_ambiguous_reference_orders,
    materialize_reference_orders, parse_command,
)
from opendirector.infrastructure.creation_records import CommitRecord

root = Path(__file__).resolve().parents[2]
before = 'be2f312dc083a4bbbe946ee0fcdacf1b0d4a58a4'
path = 'packages/core/src/opendirector/infrastructure/creation_records.py'
source = subprocess.check_output(['git', 'show', f'{before}:{path}'], cwd=root, encoding='utf-8')
previous = ModuleType('previous_creation_records')
sys.modules[previous.__name__] = previous
exec(compile(source, path, 'exec'), previous.__dict__)

sample = json.loads(Path(__file__).with_name('storage-roundtrip.json').read_text(encoding='utf-8'))['legacy_input']


def record_fields(command, mode):
    stored = parse_command(command.model_dump(mode='json'))
    version = {'schemaVersion': 1}
    if mode == 'legacy':
        stored = parse_command(command.model_dump(mode='json', context={'reference_order': 'legacy'}))
        fingerprint = command_fingerprint(stored, order_rule='legacy')
    elif mode == 'legacy_compatible_rejection':
        stored = materialize_reference_orders(command)
        fingerprint = command_fingerprint(stored, order_rule='legacy')
        version = {}
    else:
        fingerprint = command_fingerprint(command)
    receipt = CommandReceipt.model_construct(
        inputFingerprint=fingerprint, status='rejected' if not version else 'applied'
    )
    return dict(command=stored, receipt=receipt, **version)


checks = {}
for batched in (False, True):
    inputs = []
    for orders in product((None, 0, 1, 7), repeat=2):
        raw = deepcopy(sample)
        for reference, order in zip(raw['payload']['references'], orders):
            if order is None:
                reference.pop('order', None)
            else:
                reference['order'] = order
        if batched:
            operation = {name: raw.pop(name) for name in ('type', 'payload')}
            raw.update(type='creation.batch', payload={'operations': [operation]})
        inputs.append(parse_command(raw))
    count = 0
    for command in inputs:
        modes = ['legacy', 'current']
        if has_ambiguous_reference_orders(command):
            modes.append('legacy_compatible_rejection')
        for mode in modes:
            fields = record_fields(command, mode)
            old = previous.CommitRecord.model_construct(**fields)
            new = CommitRecord.model_construct(**fields)
            assert old.model_dump_json(exclude={'snapshot', 'event', 'previousHead'}) == new.model_dump_json(
                exclude={'snapshot', 'event', 'previousHead'})
            for incoming in inputs:
                assert old.matches_command(incoming) == new.matches_command(incoming)
                count += 1
    checks['batch' if batched else 'direct'] = count

print(json.dumps(dict(
    previous=before,
    candidate=subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=root, text=True).strip(),
    identical_match_decisions=checks,
), indent=2))
