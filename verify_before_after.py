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


def create_payload(spec, item, refs, *, title, x, y, two_tokens):
    prompt_parts = [
        {'type': 'text', 'text': 'Use '},
        {'type': 'reference', 'referenceId': refs[0]},
    ]
    if two_tokens:
        prompt_parts.extend([
            {'type': 'text', 'text': ' with '},
            {'type': 'reference', 'referenceId': refs[1]},
        ])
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


probe = sys.argv[1]
writer = DIR / 'before' if probe == 'before' else CANDIDATE
upstream = DIR / 'upstream'
raw = create_payload(SPEC, TARGET, REFERENCES, title='Rejected reference', x=530, y=160, two_tokens=True)
raw['payload']['references'][1]['source']['id'] = uid(99)
request = write('rejected-input.json', raw)
operation = uid(15)

def request_rejection(repo, env, url, document):
    return run_cli(repo, env, url, '--operation-id', operation, 'canvas', 'create-generation', '--file', str(document))

with TemporaryDirectory(prefix='opendirector-creation-a1-rejected-') as root:
    with fixture_server(upstream, probe + '-seed', root) as (client, url, env):
        seed(upstream, env, url)
        before = project_state(client)
    with fixture_server(writer, probe + '-writer', root) as (client, url, env):
        result, receipt = request_rejection(writer, env, url, request)
        after = project_state(client)
        assert result == 1 and receipt['status'] == 'rejected'
        assert receipt['issues'][0]['code'] == 'missing_object'
        assert after == before and not after['jobs']
        assert client.get(f'/api/creation/projects/{PROJECT}/receipts/{operation}').json() == receipt
        print(probe, receipt['status'], receipt['issues'][0]['code'], 'same snapshot', flush=True)
    with fixture_server(upstream, probe + '-upstream', root) as (client, url, env):
        older = client.get(f'/api/creation/projects/{PROJECT}')
        expected = 409 if probe == 'before' else 200
        print(probe, 'old project GET:', older.status_code, older.json().get('code'), flush=True)
        assert older.status_code == expected, older.text
        output = dict(receipt=receipt, snapshotUnchanged=after==before, olderStatus=older.status_code,
            olderError=older.json().get('code'), olderSameSnapshot=older.json()==before)
        if probe == 'after':
            open_session = str(UUID(int=16, version=4))
            opened = client.post(f'/api/creation/projects/{PROJECT}/open', headers={'X-OpenDirector-Session': open_session})
            assert opened.status_code == 200, opened.text
            assert opened.json() == before
            old_receipt = client.get(f'/api/creation/projects/{PROJECT}/receipts/{operation}')
            assert old_receipt.status_code == 200 and old_receipt.json() == receipt, old_receipt.text
            client.delete(f'/api/creation/sessions/{open_session}').raise_for_status()
            output['olderOpenStatus'] = opened.status_code
            output['olderReceiptUnchanged'] = old_receipt.json() == receipt
            retry_exit, older_retry = request_rejection(upstream, env, url, request)
            assert retry_exit == 1 and older_retry['code'] == 'command_conflict', older_retry
            output['olderOmittedRetryCode'] = older_retry['code']
            print(probe, 'old receipt GET: identical; old omitted retry:', older_retry['code'], flush=True)
    write(f'{probe}-results.json', output)
