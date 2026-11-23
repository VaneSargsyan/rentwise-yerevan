"""Allowlisted source-only archive. Never visits data/incoming or runtime datasets."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import re
import tarfile

ROOT = Path(__file__).resolve().parents[1]
REFERENCES = ('data/reference/yerevan_geography_v1.json',
              'data/reference/yerevan_geography_v1.audit.json',
              'data/ontology/yerevan_rentals_v0_1_0.ttl')
DENIED = {'node_modules', 'venv', '.venv', '__pycache__', 'dist', '.git', 'evidence', 'incoming', 'raw', 'processed', 'cache'}


def selected_files():
    paths = set()
    # Traverse only named source roots. No recursive repository/data walk.
    for directory, suffixes in (('backend/app', {'.py'}), ('backend/tests', {'.py'}),
                                ('scripts', {'.py', '.sh'}),
                                ('frontend/src', {'.js', '.jsx', '.css', '.svg', '.png'}),
                                ('frontend/tests', {'.js', '.mjs', '.json'}),
                                ('frontend/public', {'.svg'}), ('docs/submission', {'.md'})):
        for path in (ROOT / directory).rglob('*'):
            relative = path.relative_to(ROOT)
            if not set(relative.parts) & DENIED and path.suffix in suffixes:
                if path.is_symlink():
                    raise ValueError('symlink_in_source')
                if path.is_file():
                    paths.add(relative.as_posix())
    paths.update(('README.md', 'backend/requirements.txt', 'frontend/package.json',
                  'frontend/package-lock.json', 'frontend/index.html', 'frontend/research-demo/index.html',
                  'frontend/vite.config.js', 'frontend/researchProxy.js', 'frontend/legacyProxy.js',
                  'backend/tests/fixtures/wse/synthetic_properties.json',
                  'backend/tests/fixtures/wse_catalog/catalog.html',
                  'backend/tests/fixtures/wse_catalog/detail.html',
                  'scripts/synthetic-weekly.crontab.example'))
    paths.update(REFERENCES)  # Owner-approved three unverified reference assets only.
    return sorted(paths)


def build(output):
    output = Path(output).resolve()
    if output == ROOT or ROOT in output.parents:
        raise ValueError('use_external_output_directory')
    output.mkdir(parents=True, exist_ok=True)
    contents = {}
    for name in selected_files():
        path = ROOT / name
        if path.is_symlink():
            raise ValueError('symlink_in_source')
        data = path.read_bytes()  # Only already-selected paths; never rental data.
        if path.suffix != '.png':
            text = data.decode('utf-8')
            if re.search(r'-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----|AKIA[0-9A-Z]{16}|ghp_[A-Za-z0-9]{36}', text):
                raise ValueError('credential_pattern_in_source')
        contents[name] = data
    manifest = dict(version='source-handoff-1.0.0', scope='synthetic research source and tests',
                    reference_assets=list(REFERENCES), reference_coordinates_verified=False,
                    operational_acquisition='DENY',
                    files={name: hashlib.sha256(data).hexdigest() for name, data in contents.items()})
    contents['HANDOFF_FILES.json'] = (json.dumps(manifest, sort_keys=True, indent=2) + '\n').encode()
    archive = output / 'rentwise-yerevan-source.tar.gz'
    with tarfile.open(archive, 'w:gz') as tar:
        for name, data in sorted(contents.items()):
            info = tarfile.TarInfo('rentwise-yerevan/' + name)
            info.size = len(data); info.mode = 0o644; info.mtime = 0
            tar.addfile(info, io.BytesIO(data))
    with tarfile.open(archive) as tar:
        assert len(tar.getmembers()) == len(contents)
        for member in tar:
            name = member.name.removeprefix('rentwise-yerevan/') if hasattr(str, 'removeprefix') else member.name[len('rentwise-yerevan/'):]
            assert name in contents and member.isfile()
            assert tar.extractfile(member).read() == contents[name]
    result = dict(archive=str(archive), archive_sha256=hashlib.sha256(archive.read_bytes()).hexdigest(),
                  member_count=len(contents), source_file_count=len(manifest['files']),
                  excluded_dataset_trees_visited=False, credential_pattern_scan='passed')
    (output / 'archive_receipt.json').write_text(json.dumps(result, sort_keys=True, indent=2) + '\n')
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', required=True)
    print(json.dumps(build(parser.parse_args().output), sort_keys=True))
