#!/usr/bin/env python3
"""Stand-in for llvm-config: the real one in Termux is an Android binary and
cannot run on the build machine. usage: llvm-config.py <prefix> <args>...
"""
import pathlib
import re
import sys

prefix, args = pathlib.Path(sys.argv[1]), sys.argv[2:]
libdir, incdir = prefix / 'lib', prefix / 'include'
archives = sorted(p for p in libdir.glob('libLLVM*.a') if p.name != 'libLLVMSPIRVLib.a')
assert archives, f'no LLVM static libraries in {libdir}'
# Termux links Polly into LLVM; the extras come from build-extras.sh
extras = sorted(libdir.glob('libPolly*.a'))
extras += [libdir / 'libndkcompat.a', libdir / 'libzstd.a']


def version():
    text = (incdir / 'llvm/Config/llvm-config.h').read_text()
    return re.search(r'#define LLVM_VERSION_STRING "([^"]+)"', text)[1]


if '--version' in args:
    print(version())
elif '--components' in args:
    print(*[p.name[len('libLLVM'):-len('.a')].lower() for p in archives],
          'engine', 'all-targets', 'native')
elif '--cppflags' in args:
    print(f'-I{incdir} -D__STDC_CONSTANT_MACROS -D__STDC_FORMAT_MACROS -D__STDC_LIMIT_MACROS')
elif '--has-rtti' in args:
    print('YES')
elif '--shared-mode' in args:
    print('static')
elif '--libfiles' in args:
    print(*archives)
elif '--libs' in args:
    print(f'-L{libdir}', *archives, *extras, '-lz')
elif '--libdir' in args:
    print(libdir)
elif '--includedir' in args:
    print(incdir)
elif '--bindir' in args:
    print(prefix / 'bin')
elif '--prefix' in args or '--obj-root' in args:
    print(prefix)
elif '--targets-built' in args:
    print('AArch64 SPIRV')
else:
    sys.exit(f'llvm-config.py: unsupported arguments {args}')
