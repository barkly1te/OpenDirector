from contextlib import contextmanager
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
from tempfile import TemporaryDirectory
import time
from uuid import UUID

import httpx
from PIL import Image, ImageDraw

PROJECT = str(UUID(int=1, version=4))
SPEC = str(UUID(int=2, version=4))
TARGET = str(UUID(int=3, version=4))
SOURCES = [str(UUID(int=i, version=4)) for i in (4, 5)]
REFERENCES = [str(UUID(int=i, version=4)) for i in (6, 7)]
LABELS = ['Blue reference', 'Orange reference']
DIR = Path(__file__).parent
CANDIDATE = Path.cwd()
ENV = {key: value for key, value in os.environ.items() if not key.startswith('OPENDIRECTOR_')}


@contextmanager
def fixture_server(repo, label, root):
    env = {**ENV, 'PYTHONPATH': os.pathsep.join(map(str, (repo / 'packages/core/src', repo / 'apps/api/src')))}
    with socket.socket() as listener:
        listener.bind(('127.0.0.1', 0))
        port = listener.getsockname()[1]
    url = f'http://127.0.0.1:{port}'
    with (DIR / f'{label}-server.log').open('w') as log:
        server = subprocess.Popen(
            [sys.executable, str(repo / 'tests/browser/creation_server.py'), '--empty-models',
             '--port', str(port), '--root', root],
            cwd=repo, env=env, stdout=log, stderr=subprocess.STDOUT,
        )
        try:
            with httpx.Client(base_url=url, headers={'X-OpenDirector-Request': '1', 'Accept-Language': 'en-US'}, trust_env=False) as client:
                for _ in range(100):
                    if server.poll() is not None:
                        raise RuntimeError(f'Server exited; see {log.name}')
                    try:
                        if client.get('/api/creation-test-health').json()['isolated']:
                            break
                    except (httpx.TransportError, ValueError, KeyError):
                        time.sleep(.1)
                else:
                    raise RuntimeError(f'Server did not become ready; see {log.name}')
                yield client, url, env
        finally:
            server.terminate()
            server.wait(timeout=15)


def run_cli(repo, env, url, *args):
    proc = subprocess.run(
        [sys.executable, '-m', 'opendirector.cli', '--url', url, '--project', PROJECT, *args],
        cwd=repo, env=env, capture_output=True, text=True, timeout=30,
    )
    if not proc.stdout.strip():
        raise RuntimeError(f'{args}: {proc.stderr}')
    return proc.returncode, json.loads(proc.stdout)


def uid(i):
    return str(UUID(int=i, version=4))


def write(name, value):
    path = DIR / name
    path.write_text(json.dumps(value, indent=2) + '\n')
    return path


def project_state(client):
    r = client.get(f'/api/creation/projects/{PROJECT}')
    r.raise_for_status()
    return r.json()


def seed(repo, env, url):
    def cli(*args):
        code, receipt = run_cli(repo, env, url, *args)
        assert code == 0 and receipt['status'] == 'applied', (args, code, receipt)
        return receipt

    cli('project', 'create', '--name', 'A1 reference order replay')
    for i, (color, title, node_id) in enumerate(zip(('#2c75c4', '#df6c30'), LABELS, SOURCES)):
        image = Image.new('RGB', (288, 216), color)
        draw = ImageDraw.Draw(image)
        shape = draw.ellipse if i == 0 else draw.rectangle
        shape((69, 33, 219, 183), outline='white', width=12)
        filename = DIR / f'reference-{i}.png'
        image.save(filename)
        receipt = cli('asset', 'import', str(filename), '--kind', 'image', '--name', title + '.png')
        asset = next(item for item in receipt['changed'] if item['objectType'] == 'asset')
        cli('canvas', 'add-material', '--asset', asset['id'], '--item-id', node_id,
            '--title', title, '--x', '0', '--y', str(i * 335))


def create_payload(spec, item, refs, *, title, x, y):
    prompt_parts = [
        {'type': 'text', 'text': 'Use '},
        {'type': 'reference', 'referenceId': refs[0]},
        {'type': 'text', 'text': ' with '},
        {'type': 'reference', 'referenceId': refs[1]},
    ]
    return {
        'type': 'canvas.createGeneration',
        'payload': {
            'spec': {'id': spec, 'projectId': PROJECT, 'kind': 'image',
                     'purpose': 'generation', 'promptContent': prompt_parts},
            'item': {'id': item, 'projectId': PROJECT, 'kind': 'image', 'title': title,
                     'position': {'x': x, 'y': y},
                     'binding': {'role': 'generation', 'objectRef': {'id': spec}}},
            'references': [
                {'id': ref, 'projectId': PROJECT, 'targetSpecId': spec,
                 'binding': 'follow_current', 'source': {'id': source}}
                for ref, source in zip(refs, SOURCES)
            ],
        },
    }


upstream = DIR / 'upstream'
payload = create_payload(SPEC, TARGET, REFERENCES, title='Rejected reference', x=530, y=160)
payload['payload']['references'][0]['order'] = 7
payload['payload']['references'][1]['source']['id'] = uid(99)
request = write('round-trip-request.json', payload)
changed = json.loads(json.dumps(payload))
changed['payload']['references'][1]['order'] = 0
changed_file = write('round-trip-changed-request.json', changed)
command_id = uid(15)
edit_id = uid(16)

def submit(repo, env, url, document):
    return run_cli(repo, env, url, '--operation-id', command_id, 'canvas', 'create-generation', '--file', str(document))

def record_file(project, command_id):
    matches = list((Path(project) / 'projects').glob(f'*/commits/{command_id}.json'))
    (path,) = matches
    return path

def revision(repo):
    return subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=repo, text=True).strip()

with TemporaryDirectory(prefix='opendirector-creation-a1-score90-') as project:
    with fixture_server(upstream, 'seed', project) as (client, url, env):
        seed(upstream, env, url)
        before = project_state(client)

    with fixture_server(CANDIDATE, 'reject', project) as (client, url, env):
        status, rejected = submit(CANDIDATE, env, url, request)
        assert status == 1 and rejected['status'] == 'rejected', rejected
        assert rejected['issues'][0]['code'] == 'missing_object'
        assert project_state(client) == before
        first_bytes = record_file(project, command_id).read_bytes()
        print('patch rejected, snapshot unchanged', flush=True)

    with fixture_server(upstream, 'continue-on-older-build', project) as (client, url, env):
        assert project_state(client) == before
        assert client.get(f'/api/creation/projects/{PROJECT}/receipts/{command_id}').json() == rejected
        edit_status, edited = run_cli(upstream, env, url, '--operation-id', edit_id, 'asset', 'write-text',
            '--name', 'edited-in-old-build.md', '--text', 'Saved while using the older build.')
        assert edit_status == 0 and edited['status'] == 'applied', edited
        saved_receipt_response = client.get(f'/api/creation/projects/{PROJECT}/receipts/{edit_id}')
        saved_receipt_response.raise_for_status()
        older_edit_receipt = saved_receipt_response.json()
        assert older_edit_receipt['status'] == 'applied'
        older_saved = project_state(client)
        assert older_saved['eventCursor'] == before['eventCursor'] + 1
        assert any(a['name'] == 'edited-in-old-build.md' for a in older_saved['assets'])
        assert record_file(project, command_id).read_bytes() == first_bytes
        assert json.loads(record_file(project, edit_id).read_bytes())['schemaVersion'] == 1
        print('old build reopened and saved a new text asset; rejection record bytes unchanged', flush=True)

    with fixture_server(CANDIDATE, 'upgrade-again', project) as (client, url, env):
        assert project_state(client) == older_saved
        status, retried = submit(CANDIDATE, env, url, request)
        assert status == 1 and retried == rejected
        status, conflicting = submit(CANDIDATE, env, url, changed_file)
        assert status == 1 and conflicting['code'] == 'command_conflict'
        assert project_state(client) == older_saved
        assert record_file(project, command_id).read_bytes() == first_bytes
        assert client.get(f'/api/creation/projects/{PROJECT}/receipts/{edit_id}').json() == older_edit_receipt
        assert not older_saved['jobs']
        print('patched build replays the exact rejection and rejects changed input; older edit remains', flush=True)
        write('round-trip-results.json', dict(oldRevision=revision(upstream), patchedRevision=revision(CANDIDATE),
            rejected=rejected, oldEdit=older_edit_receipt, replayed=retried, changedInput=conflicting,
            sameReceipt=retried==rejected, durableBytesUnchanged=True, oldEditPreserved=True,
            cursorBefore=before['eventCursor'], cursorAfter=older_saved['eventCursor']))
