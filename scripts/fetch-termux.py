#!/usr/bin/env python3
"""Fetch prebuilt Android arm64 LLVM, Clang, SPIR-V and libclc from the Termux
package repository. Building LLVM for Android ourselves would take hours.

usage: fetch-termux.py <outdir>   -> <outdir>/usr and <outdir>/pkgconfig
"""
import hashlib
import io
import os
import pathlib
import re
import sys
import tarfile
import urllib.request

REPO = 'https://packages.termux.dev/apt/termux-main/'
PACKAGES = ['libllvm', 'libllvm-static', 'clang', 'spirv-llvm-translator',
            'spirv-tools', 'spirv-headers', 'libclc', 'zstd']
TERMUX_PREFIX = '/data/data/com.termux/files/usr'
WANTED = re.compile(r'^(include/|share/clc/spirv|share/pkgconfig/|lib/pkgconfig/'
                    r'|lib/clang/[^/]+/include/|lib/(libLLVM|libclang|libSPIRV|libPolly)[^/]*\.a$)')

out = pathlib.Path(sys.argv[1]).resolve()
usr = out / 'usr'


def get(url):
    request = urllib.request.Request(url, headers={'User-Agent': 'curl/8'})
    with urllib.request.urlopen(request, timeout=300) as response:
        return response.read()


index = {}
for block in get(REPO + 'dists/stable/main/binary-aarch64/Packages').decode().split('\n\n'):
    fields = dict(re.findall(r'^([A-Za-z0-9-]+): (.*)$', block, re.M))
    if 'Package' in fields:
        index[fields['Package']] = fields


def data_tar(deb):
    pos = 8
    while pos < len(deb):
        name = deb[pos:pos + 16].decode().strip().rstrip('/')
        size = int(deb[pos + 48:pos + 58])
        if name.startswith('data.tar'):
            return tarfile.open(fileobj=io.BytesIO(deb[pos + 60:pos + 60 + size]))
        pos += 60 + size + (size & 1)
    raise SystemExit('no data.tar in package')


for package in PACKAGES:
    info = index[package]
    print(package, info['Version'], flush=True)
    deb = get(REPO + info['Filename'])
    assert hashlib.sha256(deb).hexdigest() == info['SHA256'], package
    with data_tar(deb) as archive:
        for member in archive:
            path = member.name.lstrip('.')
            if not path.startswith(TERMUX_PREFIX + '/'):
                continue
            rel = path[len(TERMUX_PREFIX) + 1:]
            if not WANTED.match(rel) or member.isdir():
                continue
            dest = usr / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            if member.issym():
                if not dest.is_symlink():
                    os.symlink(member.linkname, dest)
            else:
                dest.write_bytes(archive.extractfile(member).read())

# pkg-config must see these three and nothing else from Termux
pc = out / 'pkgconfig'
pc.mkdir(exist_ok=True)
for name in ('LLVMSPIRVLib', 'SPIRV-Tools', 'libclc'):
    found = [p for p in (usr / 'lib/pkgconfig' / f'{name}.pc', usr / 'share/pkgconfig' / f'{name}.pc')
             if p.exists()]
    text = found[0].read_text().replace(TERMUX_PREFIX, str(usr))
    (pc / f'{name}.pc').write_text(text)
    print(f'--- {name}.pc\n{text}')
