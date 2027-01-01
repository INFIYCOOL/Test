#!/usr/bin/env python3
"""usage: package-opencl.py <libdir> <llvm-readelf> <outdir> <build-number>"""
import pathlib
import re
import subprocess
import sys
import zipfile

libdir, readelf, out, run = (pathlib.Path(sys.argv[1]), sys.argv[2],
                             pathlib.Path(sys.argv[3]), int(sys.argv[4]))
out.mkdir(parents=True, exist_ok=True)
ksu = pathlib.Path(__file__).resolve().parent.parent / 'ksu'
LIBS = ['libOpenCL.so', 'libRusticlOpenCL.so', 'libclc_llvm.so']

needed = set()
for lib in LIBS:
    text = subprocess.check_output([readelf, '-d', str(libdir / lib)], text=True)
    needed.update(re.findall(r'\(NEEDED\).*\[(.+)\]', text))
needed -= set(LIBS)
print('needed from the ROM:', *sorted(needed))


def add(z, name, data):
    info = zipfile.ZipInfo(name, (2026, 1, 1, 0, 0, 0))
    info.external_attr = 0o100644 << 16
    info.compress_type = zipfile.ZIP_DEFLATED
    z.writestr(info, data, compresslevel=9)


with zipfile.ZipFile(out / f'Mesa_26.3.3_OpenCL_a509_whyred_tulip_KSU_trial_b{run}.zip', 'w') as z:
    add(z, 'module.prop', (ksu / 'opencl/module.prop').read_text().replace('@CODE@', str(run)))
    add(z, 'system.prop', (ksu / 'opencl/system.prop').read_bytes())
    script = (ksu / 'opencl/customize.sh').read_text()
    add(z, 'customize.sh', script.replace('@NEEDED@', ' '.join(sorted(needed))))
    # the trial-mode boot scripts are the same for both modules
    for name in ('post-fs-data.sh', 'service.sh'):
        add(z, name, (ksu / 'vulkan' / name).read_bytes())
    add(z, 'test.sh', (ksu / 'opencl/test.sh').read_bytes())
    add(z, 'cltest', (libdir / 'cltest').read_bytes())
    for lib in LIBS:
        add(z, f'system/vendor/lib64/{lib}', (libdir / lib).read_bytes())
