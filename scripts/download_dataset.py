"""Download and verify the frozen 5000-image dataset and saved predictions."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import stat
from zipfile import ZipFile

import requests

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / 'configs/dataset_release.json'


def sha256(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def extract_verified(archive_path, destination, expected_sha256, bundle):
    """Only restore hash-verified files inside the declared data/results folder."""
    if sha256(archive_path) != expected_sha256:
        raise ValueError(f'Archive SHA256 mismatch: {archive_path}')
    destination = destination.resolve()
    prefix = 'data' if bundle == 'dataset' else 'results'
    with ZipFile(archive_path) as archive:
        manifest = json.loads(archive.read('bundle_manifest.json'))
        if manifest['bundle'] != bundle:
            raise ValueError('Archive does not contain the requested bundle')
        records = manifest['files']
        names = [record['path'] for record in records]
        if len(names) != len(set(names)):
            raise ValueError('Archive manifest contains duplicate paths')
        if set(archive.namelist()) != set(names) | {'bundle_manifest.json'}:
            raise ValueError('Archive files do not match its manifest')
        planned = []
        # Validate all paths and existing files before writing anything.
        for record in records:
            path = PurePosixPath(record['path'])
            if path.is_absolute() or '\\' in record['path'] or '..' in path.parts or not path.parts or path.parts[0] != prefix:
                raise ValueError(f'Unsafe archive path: {record["path"]}')
            info = archive.getinfo(record['path'])
            if stat.S_ISLNK(info.external_attr >> 16):
                raise ValueError('Archive symlinks are not supported')
            target = (destination / Path(*path.parts)).resolve()
            if not target.is_relative_to(destination):
                raise ValueError('Archive path escapes the project directory')
            if info.file_size != record['bytes']:
                raise ValueError(f'Incorrect file size: {record["path"]}')
            if target.exists():
                if not target.is_file() or sha256(target) != record['sha256']:
                    raise ValueError(f'Existing file differs from frozen data: {target}. Back it up before restoring.')
                continue
            planned.append((record, target))
        for i, (record, target) in enumerate(planned, 1):
            data = archive.read(record['path'])
            if hashlib.sha256(data).hexdigest() != record['sha256']:
                raise ValueError(f'File SHA256 mismatch: {record["path"]}')
            target.parent.mkdir(parents=True, exist_ok=True)
            temporary = target.with_name(target.name + '.part')
            temporary.write_bytes(data)
            temporary.replace(target)
            if i % 500 == 0 or i == len(planned):
                print(f'Restored {i}/{len(planned)} files', flush=True)
    return {'bundle': bundle, 'files': len(records), 'restored': len(planned), 'already_verified': len(records) - len(planned)}


def download(spec, cache):
    cache.mkdir(parents=True, exist_ok=True)
    path = cache / spec['filename']
    if path.is_file() and sha256(path) == spec['sha256']:
        return path
    temporary = path.with_name(path.name + '.part')
    done = 0
    with requests.get(spec['url'], stream=True, timeout=(20, 120)) as response:
        response.raise_for_status()
        with temporary.open('wb') as stream:
            for chunk in response.iter_content(1024 * 1024):
                stream.write(chunk)
                previous = done
                done += len(chunk)
                if done // (32 * 1024 * 1024) != previous // (32 * 1024 * 1024):
                    print(f'Downloaded {done / 1e6:.1f}/{spec["bytes"] / 1e6:.1f} MB', flush=True)
    if done != spec['bytes'] or sha256(temporary) != spec['sha256']:
        raise ValueError('Downloaded file failed size/SHA256 validation')
    temporary.replace(path)
    return path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--bundle', choices=['dataset', 'predictions', 'all'], default='dataset')
    parser.add_argument('--archive', type=Path, help='Use an already-downloaded ZIP instead of downloading it')
    args = parser.parse_args()
    if args.archive and args.bundle == 'all':
        parser.error('--archive requires one specific --bundle')
    config = json.loads(CONFIG.read_text(encoding='utf-8'))
    selected = ['dataset', 'predictions'] if args.bundle == 'all' else [args.bundle]
    for name in selected:
        spec = config['bundles'][name]
        archive = args.archive or download(spec, ROOT / '.cache/datasets')
        result = extract_verified(archive, ROOT, spec['sha256'], name)
        print(json.dumps(result, ensure_ascii=False), flush=True)


if __name__ == '__main__':
    main()
