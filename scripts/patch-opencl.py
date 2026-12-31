#!/usr/bin/env python3
"""Changes to the merged Mesa tree that only the OpenCL build needs.
Run inside the checkout. Each edit asserts its anchor.
"""


def edit(path, anchor, new):
    text = open(path).read()
    assert text.count(anchor) == 1, (path, anchor)
    open(path, 'w').write(text.replace(anchor, new))


# rusticl drops any driver without get_compute_state_info, and only a6xx has one
FD5 = 'src/gallium/drivers/freedreno/a5xx/fd5_compute.c'
ANCHOR = 'void\nfd5_compute_init('
edit(FD5, ANCHOR, '''static void
fd5_get_compute_state_info(struct pipe_context *pctx, void *cso,
                           struct pipe_compute_state_object_info *cinfo)
{
   static struct ir3_shader_key key; /* static is implicitly zeroed */
   struct ir3_shader_variant *v =
      ir3_shader_variant(ir3_get_shader(cso), key, false, &pctx->debug);
   const struct fd_dev_info *info = fd_context(pctx)->screen->info;

   memset(cinfo, 0, sizeof(*cinfo));
   if (!v)
      return;

   /* one wave is 32 fibers, or 64 when the variant uses FOUR_QUADS */
   unsigned threadsize = info->threadsize_base * (v->info.double_threadsize ? 2 : 1);
   unsigned reg_file_vec4 = info->props.reg_size_vec4 * info->threadsize_base *
                            info->wave_granularity;
   unsigned regs_per_fiber = MAX2(v->info.max_reg + 1, 1);

   cinfo->simd_sizes = 1; /* emulated sub-groups, see ir3_nir.c */
   cinfo->preferred_simd_size = threadsize;
   cinfo->max_threads = MIN2(info->threadsize_base * info->max_waves,
                             reg_file_vec4 / regs_per_fiber);
   cinfo->private_memory = v->pvtmem_size;
}

''' + ANCHOR)
edit(FD5, '   pctx->delete_compute_state = ir3_shader_state_delete;\n',
     '   pctx->delete_compute_state = ir3_shader_state_delete;\n'
     '   pctx->get_compute_state_info = fd5_get_compute_state_info;\n')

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
