#!/usr/bin/env python3
"""Changes only the OpenCL build needs, on top of the merged Mesa tree and the
upstream a5xx series in patches/opencl-a5xx-upstream.patch.
Run inside the checkout. Each edit asserts its anchor.
"""


def edit(path, anchor, new):
    text = open(path).read()
    assert text.count(anchor) == 1, (path, anchor)
    open(path, 'w').write(text.replace(anchor, new))


# The sub-groups below are one work-item each; upstream reports the wave size
FD5 = 'src/gallium/drivers/freedreno/a5xx/fd5_compute.c'
edit(FD5, '   cinfo->simd_sizes = threadsize;\n',
     '   cinfo->simd_sizes = 1; /* emulated sub-groups, see ir3_nir.c */\n')

# OpenCL 3.1 needs sub-groups, which Mesa offers only on a6xx and newer. The
# spec allows any sub-group size, so make each work-item a sub-group of its own:
# every sub-group operation then has a trivial, exact result.
SCREEN = 'src/gallium/drivers/freedreno/freedreno_screen.c'
edit(SCREEN, '   caps->max_variable_threads_per_block = compiler->max_variable_workgroup_size;\n',
     '''   caps->max_variable_threads_per_block = compiler->max_variable_workgroup_size;

   if (is_a5xx(screen)) {
      caps->subgroup_sizes = 1;
      caps->max_subgroups = compiler->max_variable_workgroup_size;
   }
''')
ANCHOR = '   if (is_a6xx(screen)) {\n      caps->shader_clock = true;\n'
edit(SCREEN, ANCHOR, '''   if (is_a5xx(screen)) {
      caps->shader_subgroup_size = 1;
      caps->shader_subgroup_supported_stages = BITFIELD_BIT(MESA_SHADER_COMPUTE);
      caps->shader_subgroup_supported_features =
         PIPE_SHADER_SUBGROUP_FEATURE_BASIC |
         PIPE_SHADER_SUBGROUP_FEATURE_VOTE |
         PIPE_SHADER_SUBGROUP_FEATURE_ARITHMETIC |
         PIPE_SHADER_SUBGROUP_FEATURE_BALLOT |
         PIPE_SHADER_SUBGROUP_FEATURE_SHUFFLE |
         PIPE_SHADER_SUBGROUP_FEATURE_SHUFFLE_RELATIVE |
         PIPE_SHADER_SUBGROUP_FEATURE_ROTATE |
         PIPE_SHADER_SUBGROUP_FEATURE_ROTATE_CLUSTERED |
         PIPE_SHADER_SUBGROUP_FEATURE_CLUSTERED;
   }

''' + ANCHOR)

IR3 = 'src/freedreno/ir3/ir3_nir.c'
ANCHOR = 'static bool\nir3_nir_lower_single_lane_subgroup_instr('
edit(IR3, ANCHOR, '''/* What ir3_nir_lower_single_lane_subgroup_instr does not cover, for a5xx
 * OpenCL kernels where each work-item is a sub-group.
 */
static bool
ir3_nir_lower_emulated_subgroup_instr(nir_builder *b,
                                      nir_intrinsic_instr *intrin, void *unused)
{
   b->cursor = nir_before_instr(&intrin->instr);
   nir_def *repl = NULL;
   unsigned mask_bit0 = 0;

   switch (intrin->intrinsic) {
   case nir_intrinsic_barrier:
      /* a sub-group of one never waits for anybody */
      if (nir_intrinsic_execution_scope(intrin) != SCOPE_SUBGROUP)
         return false;
      nir_intrinsic_set_execution_scope(intrin, SCOPE_NONE);
      return true;
   case nir_intrinsic_load_subgroup_id:
      repl = nir_load_local_invocation_index(b);
      break;
   case nir_intrinsic_load_num_subgroups: {
      nir_def *size = nir_load_workgroup_size(b);
      repl = nir_imul(b, nir_channel(b, size, 0),
                      nir_imul(b, nir_channel(b, size, 1), nir_channel(b, size, 2)));
      break;
   }
   case nir_intrinsic_load_subgroup_eq_mask:
   case nir_intrinsic_load_subgroup_ge_mask:
   case nir_intrinsic_load_subgroup_le_mask:
      mask_bit0 = 1;
      FALLTHROUGH;
   case nir_intrinsic_load_subgroup_gt_mask:
   case nir_intrinsic_load_subgroup_lt_mask: {
      nir_def *comps[4];
      for (unsigned i = 0; i < intrin->def.num_components; i++)
         comps[i] = nir_imm_intN_t(b, i ? 0 : mask_bit0, intrin->def.bit_size);
      repl = nir_vec(b, comps, intrin->def.num_components);
      break;
   }
   default:
      return false;
   }

   nir_def_rewrite_uses(&intrin->def, repl);
   nir_instr_remove(&intrin->instr);
   return true;
}

''' + ANCHOR)
edit(IR3, '''      bool single_lane_subgroup =
         !(mesa_shader_stage_is_compute(s->info.stage) ||
           compiler->info->props.has_getfiberid);
''', '''      bool emulate_subgroups =
         compiler->gen == 5 && s->info.stage == MESA_SHADER_KERNEL;
      bool single_lane_subgroup =
         emulate_subgroups ||
         !(mesa_shader_stage_is_compute(s->info.stage) ||
           compiler->info->props.has_getfiberid);
''')
edit(IR3, '''      OPT(s, nir_lower_subgroups, &options);
      if (!single_lane_subgroup) {
         OPT(s, ir3_nir_lower_shuffle, shader);
      }
''', '''      OPT(s, nir_lower_subgroups, &options);
      if (emulate_subgroups) {
         /* again: nir_lower_subgroups may have introduced new queries */
         NIR_PASS(_, s, nir_shader_intrinsics_pass,
                  ir3_nir_lower_single_lane_subgroup_instr,
                  nir_metadata_control_flow, NULL);
         NIR_PASS(_, s, nir_shader_intrinsics_pass,
                  ir3_nir_lower_emulated_subgroup_instr,
                  nir_metadata_control_flow, NULL);
         NIR_PASS(_, s, nir_lower_compute_system_values, NULL);
      }
      if (!single_lane_subgroup) {
         OPT(s, ir3_nir_lower_shuffle, shader);
      }
''')

print('OpenCL patches applied')
