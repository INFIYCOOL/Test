#!/usr/bin/env python3
"""Three-way merge of upstream Mesa (base -> theirs) into the fork checkout (ours = HEAD).

usage: merge.py <base-commit> <theirs-commit>   (run inside the checkout)
"""
import os
import subprocess
import sys
import tempfile


def git(*args):
    return subprocess.run(['git', *args], check=True, stdout=subprocess.PIPE).stdout


def tree(rev):
    out = {}
    for entry in git('ls-tree', '-r', '-z', '--full-tree', rev).split(b'\0'):
        if entry:
            meta, path = entry.split(b'\t', 1)
            mode, _, sha = meta.split()
            out[path.decode()] = (mode.decode(), sha.decode())
    return out


def blob(entry):
    return git('cat-file', 'blob', entry[1]) if entry else b''


def write(path, mode, data):
    if os.path.dirname(path):
        os.makedirs(os.path.dirname(path), exist_ok=True)
    if os.path.lexists(path):
        os.remove(path)
    if mode == '120000':
        os.symlink(data.decode(), path)
        return
    with open(path, 'wb') as f:
        f.write(data)
    os.chmod(path, 0o755 if mode == '100755' else 0o644)


base, theirs = tree(sys.argv[1]), tree(sys.argv[2])
ours = tree('HEAD')
conflicts, changed = [], 0

for path in sorted(set(base) | set(theirs)):
    b, t, o = base.get(path), theirs.get(path), ours.get(path)
    if b == t or o == t:
        continue
    changed += 1
    if o == b:
        if t is None:
            os.remove(path)
        else:
            write(path, t[0], blob(t))
        continue
    if o is None or t is None:
        sys.exit(f'add/delete conflict: {path}')
    with tempfile.TemporaryDirectory() as d:
        names = []
        for name, entry in (('fork', o), ('base', b), ('upstream', t)):
            names.append(os.path.join(d, name))
            with open(names[-1], 'wb') as f:
                f.write(blob(entry))
        r = subprocess.run(['diff3', '-m', '-E', *names], stdout=subprocess.PIPE)
    if r.returncode > 1:
        sys.exit(f'diff3 failed: {path}')
    if r.returncode == 1:
        conflicts.append(path)
    write(path, t[0], r.stdout)

print(f'{changed} files taken from upstream or merged')
for path in conflicts:
    print('conflict:', path)
