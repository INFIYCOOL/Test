#!/usr/bin/env python3
"""Resolve the five merge conflicts between the fork and mesa-26.3.3, plus one
table row the textual merge loses. Run inside the merged checkout. Every step
asserts what it expects, so a changed input stops the build instead of guessing.
"""
import re

PAT = re.compile(r'^<<<<<<< [^\n]*\n(.*?)^=======\n(.*?)^>>>>>>> [^\n]*\n', re.S | re.M)


def fix(path, picks):
    text = open(path).read()
    hunks = PAT.findall(text)
    assert len(hunks) == len(picks), (path, len(hunks))
    it = iter(picks)
    open(path, 'w').write(PAT.sub(lambda m: next(it)(m[1], m[2]), text))


def replace_once(path, old, new):
    text = open(path).read()
    assert text.count(old) >= 1, (path, old)
    open(path, 'w').write(text.replace(old, new, 1))


def fork(a, b):
    return a


# Vulkan: keep the fork's render-mode workaround and add upstream's preemption patching
def preemption(a, b):
    return a + '\n' + b[b.index('   if (CHIP == A6XX'):]


def layered(a, b):
    old = '.VALVE_fragment_density_map_layered = !is_a5xx,'
    assert old in a
    return a.replace(old, '.VALVE_fragment_density_map_layered =\n'
                          '         !is_a5xx && device->info->props.has_hw_multiview,')


def fdm(a, b):
    assert 'Layered = !is_a5xx;' in a
    return a.replace('= !is_a5xx;', '= !is_a5xx && pdevice->info->props.has_hw_multiview;')


fix('src/freedreno/vulkan/tu_cmd_buffer.cc', [preemption])
fix('src/freedreno/vulkan/tu_device.cc', [fork, layered, fork, fdm])

# A merge without this row shifts the a5xx event table by one and hangs the GPU
replace_once('src/freedreno/common/freedreno_gpu_event.h',
             '    {CACHE_FLUSH_TS, true},           /* FD_CACHE_CLEAN */\n',
             '    {CACHE_FLUSH_TS, true},           /* FD_CACHE_FLUSH_TS */\n'
             '    {CACHE_FLUSH_TS, true},           /* FD_CACHE_CLEAN */\n')

# OpenCL: upstream replaced nir.inline(lib_clc) with separate link/inline passes.
# The fork's lowering passes match on calls, so they must run before those.
rusticl = 'src/gallium/frontends/rusticl/'
fix(rusticl + 'core/kernel.rs', [lambda a, b: b])
replace_once(rusticl + 'core/kernel.rs',
             '    nir_pass!(nir, rusticl_insert_libclc_config);\n',
             '    nir_pass!(nir, rusticl_insert_libclc_config);\n'
             '    if !Platform::dbg().qcom_sw_image_ops {\n'
             '        nir_pass!(nir, rusticl_lower_qcom_image_ops);\n'
             '    }\n'
             '    if fast_math {\n'
             '        nir_pass!(nir, rusticl_lower_fast_trig);\n'
             '    }\n')
fix(rusticl + 'rusticl_nir.c', [lambda a, b: b + a])
fix(rusticl + 'rusticl_nir.h', [lambda a, b: a + b])
print('conflicts resolved')
