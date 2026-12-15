#!/usr/bin/env python3
"""Restore original large experiment assets from committed binary parts (no network)."""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import tempfile

ROOT = Path(__file__).resolve().parent
MANIFEST = ROOT / 'large_assets' / 'manifest.json'

def checked_path(rel: str) -> Path:
    p = (ROOT / rel).resolve()
    if not p.is_relative_to(ROOT):
        raise ValueError(f'Unsafe manifest path: {rel}')
    return p

def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda: f.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()

def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--verify-only', action='store_true',
                        help='Validate all committed parts and combined digests; do not write outputs.')
    args = parser.parse_args()
    manifest = json.loads(MANIFEST.read_text(encoding='utf-8'))
    if manifest['schema'] != 1:
        raise ValueError('Unsupported manifest schema')
    restored = 0
    for asset in manifest['assets']:
        whole = hashlib.sha256()
        total = 0
        sources = []
        for part in asset['parts']:
            path = checked_path(part['path'])
            if path.stat().st_size != part['size'] or sha256(path) != part['sha256']:
                raise ValueError(f'Corrupt part: {part["path"]}')
            sources.append(path)
            with path.open('rb') as f:
                for block in iter(lambda: f.read(1024 * 1024), b''):
                    whole.update(block)
                    total += len(block)
        if total != asset['size'] or whole.hexdigest() != asset['sha256']:
            raise ValueError(f'Combined asset checksum mismatch: {asset["paths"][0]}')
        for rel in asset['paths']:
            dest = checked_path(rel)
            if dest.exists():
                if dest.stat().st_size != asset['size'] or sha256(dest) != asset['sha256']:
                    raise FileExistsError(f'Refusing to overwrite changed file: {rel}')
                print('Already verified:', rel)
                continue
            if args.verify_only:
                print('Parts verified (not hydrated):', rel)
                continue
            dest.parent.mkdir(parents=True, exist_ok=True)
            temp_path = None
            try:
                with tempfile.NamedTemporaryFile(dir=dest.parent, delete=False) as out:
                    temp_path = Path(out.name)
                    for source in sources:
                        with source.open('rb') as f:
                            shutil.copyfileobj(f, out)
                if temp_path.stat().st_size != asset['size'] or sha256(temp_path) != asset['sha256']:
                    raise ValueError(f'Write verification failed: {rel}')
                if dest.exists():
                    raise FileExistsError(f'File appeared during restore: {rel}')
                temp_path.replace(dest)
                restored += 1
                print('Restored:', rel)
            finally:
                if temp_path is not None and temp_path.exists():
                    temp_path.unlink()
    print(f'Verified {len(manifest["assets"])} large assets; restored {restored} paths.')

if __name__ == '__main__':
    main()
