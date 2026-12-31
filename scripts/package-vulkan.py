#!/usr/bin/env python3
"""usage: package-vulkan.py <libvulkan_freedreno.so> <outdir> <build-number>"""
import json
import pathlib
import sys
import zipfile

lib, out, run = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2]), int(sys.argv[3])
out.mkdir(parents=True, exist_ok=True)
mod = pathlib.Path(__file__).resolve().parent.parent / 'ksu' / 'vulkan'


def add(z, name, data, mode=0o644):
    info = zipfile.ZipInfo(name, (2026, 1, 1, 0, 0, 0))
    info.external_attr = (0o100000 | mode) << 16
    info.compress_type = zipfile.ZIP_DEFLATED
    z.writestr(info, data, compresslevel=9)


meta = {
    'schemaVersion': 1,
    'name': 'Turnip 26.3.3 (Adreno 509)',
    'description': 'Mesa 26.3.3 with firebird11 a5xx work',
    'author': 'firebird11 fork of Mesa',
    'packageVersion': str(5 + run),
    'vendor': 'Mesa',
    'driverVersion': '26.3.3',
    'minApi': 29,
    'libraryName': 'libvulkan_freedreno.so',
}
with zipfile.ZipFile(out / f'Turnip_26.3.3_a509_Lemon_b{run}.zip', 'w') as z:
    add(z, 'meta.json', json.dumps(meta, indent=2))
    add(z, 'libvulkan_freedreno.so', lib.read_bytes(), 0o755)

with zipfile.ZipFile(out / f'Turnip_26.3.3_a509_whyred_tulip_KSU_trial_b{run}.zip', 'w') as z:
    prop = (mod / 'module.prop').read_text().replace('@CODE@', str(4 + run))
    add(z, 'module.prop', prop)
    for name in ('customize.sh', 'post-fs-data.sh', 'service.sh'):
        add(z, name, (mod / name).read_bytes())
    add(z, 'system/vendor/lib64/hw/vulkan.turnip.so', lib.read_bytes())
