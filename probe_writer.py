import json
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

import opendirector
from opendirector.domain.creation.commands import parse_command
from opendirector.infrastructure.creation_projects import CreationProjects
from opendirector.infrastructure.local_projects import LocalProjects
if Path(opendirector.__file__).with_name('wiring.py').exists():
    from opendirector.wiring import configure_runtime
    configure_runtime()
with TemporaryDirectory() as directory:
    root = Path(directory)
    store = CreationProjects(LocalProjects(root))
    pid, session = uuid4(), str(uuid4())
    def command(kind, *, versions=(), **payload):
        return parse_command(dict(type=kind, projectId=pid, commandId=uuid4(), expectedVersions=versions, payload=payload))
    created = store.execute(command('project.create', name='Version history'))
    assert created.status == 'applied', created
    store.open(pid, session)
    missing = uuid4()
    rejected = store.execute(command('canvas.hide', itemId=missing,
        versions=[dict(objectType='canvas_item', id=missing, revision=1)]), session=session)
    assert rejected.status == 'rejected', rejected
    saved_versions = {}
    for receipt in (created, rejected):
        (path,) = list(root.glob(f'projects/*/commits/{receipt.commandId}.json'))
        record = json.loads(path.read_bytes())
        assert record['schemaVersion'] == 1
        saved_versions[receipt.status] = record['schemaVersion']
    print(json.dumps(dict(explicitSchemaVersions=saved_versions, package=str(Path(opendirector.__file__).resolve()))))
