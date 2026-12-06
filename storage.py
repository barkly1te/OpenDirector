import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from uuid import UUID, uuid4


REPO = Path(__file__).resolve().parents[2]
BASE = REPO / '.venv' / 'pr636-base-d009'
STATE = 'state.json'


def stage(name, target):
    from opendirector.domain.creation.commands import parse_command
    from opendirector.domain.projects import ProjectError
    from opendirector.infrastructure.creation_projects import CreationProjects
    from opendirector.infrastructure.local_projects import LocalProjects
    from opendirector.wiring import configure_runtime

    configure_runtime()
    disk = target / STATE
    state = json.loads(disk.read_text(encoding='utf-8')) if disk.exists() else {
        'pid': str(uuid4()), 'session': str(uuid4())
    }
    pid = state['pid']
    store = CreationProjects(LocalProjects(target / 'data'))

    def command(kind, payload, *, command_id=None):
        return dict(commandId=command_id or str(uuid4()), projectId=pid, type=kind, payload=payload)

    def execute(value):
        return store.execute(parse_command(value), session=state['session']).model_dump(mode='json')

    def snapshot():
        return store.snapshot(UUID(pid)).model_dump(mode='json')

    def generation(sources, explicit_zero=False):
        spec_id, item_id = str(uuid4()), str(uuid4())
        refs = [dict(id=str(uuid4()), projectId=pid, targetSpecId=spec_id, binding='follow_current',
                     source={'id': source}) for source in sources]
        refs[0]['order'] = 7
        if explicit_zero:
            refs[1]['order'] = 0
        return dict(type='canvas.createGeneration', payload={
            'spec': dict(id=spec_id, projectId=pid, kind='text', purpose='generation', prompt='Use both sources'),
            'item': dict(id=item_id, projectId=pid, kind='text',
                         binding=dict(role='generation', objectRef={'id': spec_id})),
            'references': refs,
        })

    import opendirector.infrastructure.creation_records as records_module
    loaded_root = BASE if name.startswith('old-') else REPO
    assert Path(records_module.__file__).resolve().is_relative_to(loaded_root / 'packages/core/src')

    if name == 'old-create':
        assert execute(command('project.create', {'name': 'Replay'}))['status'] == 'applied'
        store.open(UUID(pid), state['session'])
        sources = []
        for label in ('Character', 'Setting'):
            assert execute(command('asset.writeText', {'name': label + '.md', 'text': label}))['status'] == 'applied'
            asset = snapshot()['assets'][-1]
            source = str(uuid4())
            assert execute(command('canvas.show', {'item': dict(id=source, projectId=pid, kind='text',
                binding=dict(role='material', objectRef=dict(assetId=asset['id'], revision=asset['revision'],
                    fingerprint=asset['fingerprint'], kind='text')))}))['status'] == 'applied'
            sources.append(source)
        operation = generation(sources)
        original = command(operation['type'], operation['payload'])
        receipt = execute(original)
        assert receipt['status'] == 'applied'
        assert [ref['order'] for ref in snapshot()['references']] == [7, 0]
        state.update(original=original, original_receipt=receipt, source=sources[0], initial_snapshot=snapshot())
    elif name == 'candidate-reject':
        assert execute(state['original']) == state['original_receipt']
        assert snapshot() == state['initial_snapshot']
        cases = []
        for batch in (False, True):
            for zero in (False, True):
                op = generation([state['source'], str(uuid4())], zero)
                value = command('creation.batch', {'operations': [op]}) if batch else command(op['type'], op['payload'])
                receipt = execute(value)
                assert receipt['status'] == 'rejected'
                assert receipt['issues'][0]['code'] == 'missing_object'
                assert snapshot() == state['initial_snapshot'] and not receipt['jobIds']
                cases.append(dict(batch=batch, zero=zero, input=value, receipt=receipt))
        state['rejections'] = cases
    elif name == 'old-edit':
        assert snapshot() == state['initial_snapshot']
        for case in state['rejections']:
            receipt = store.receipt(UUID(pid), UUID(case['input']['commandId'])).model_dump(mode='json')
            assert receipt == case['receipt']
            case['old_reader_receipt'] = receipt
        result = execute(command('asset.writeText', {'name': 'old-edit.md', 'text': 'An edit made on the older build'}))
        assert result['status'] == 'applied'
        state['old_edited_snapshot'] = snapshot()
    elif name == 'candidate-replay':
        from copy import deepcopy
        assert snapshot() == state['old_edited_snapshot']
        assert execute(state['original']) == state['original_receipt']
        for case in state['rejections']:
            assert execute(case['input']) == case['receipt']
            changed = deepcopy(case['input'])
            payload = changed['payload']
            if case['batch']:
                payload = payload['operations'][0]['payload']
            if case['zero']:
                del payload['references'][1]['order']
            else:
                payload['references'][1]['order'] = 0
            try:
                execute(changed)
            except ProjectError as exc:
                assert exc.code == 'command_conflict'
            else:
                raise AssertionError('Changing order reused the original receipt')
        assert snapshot() == state['old_edited_snapshot'] and not snapshot()['jobs']
    else:
        raise ValueError(name)
    disk.write_text(json.dumps(state, ensure_ascii=False), encoding='utf-8')
    print(name, 'passed')


def run():
    with TemporaryDirectory(prefix='opendirector-pr636-replay-') as scratch:
        target = Path(scratch)
        for name, source in [('old-create', BASE), ('candidate-reject', REPO), ('old-edit', BASE),
                             ('candidate-replay', REPO)]:
            env = {**os.environ, 'PYTHONPATH': os.pathsep.join(
                str(source / part) for part in ('packages/core/src', 'apps/api/src'))}
            subprocess.run([sys.executable, __file__, name, str(target)], check=True, env=env)
        state = json.loads((target / STATE).read_text(encoding='utf-8'))
        summary = dict(
            base='d009b37e24c549b4524f3e72f5fb66ebf86f46c0',
            candidate=subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=REPO, text=True).strip(),
            legacy_input=state['original'], legacy_receipt=state['original_receipt'],
            legacy_saved_orders=[ref['order'] for ref in state['initial_snapshot']['references']],
            rejections=state['rejections'],
            old_reader_saved_edit=state['old_edited_snapshot']['assets'][-1]['name'],
            job_count=len(state['old_edited_snapshot']['jobs']), changed_order_conflicts=4,
        )
        (Path(__file__).parent / 'storage-roundtrip.json').write_text(
            json.dumps(summary, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


if __name__ == '__main__':
    if len(sys.argv) == 1:
        run()
    else:
        stage(sys.argv[1], Path(sys.argv[2]))
