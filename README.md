# Adreno 509 drivers: Turnip (Vulkan) and rusticl (OpenCL)

For Redmi Note 5 Pro (`whyred`) and Note 6 Pro (`tulip`).

Source: [firebird11/mesa](https://github.com/firebird11/mesa) (a5xx work) merged
with upstream mesa-26.3.3. `scripts/get-source.sh` rebuilds that tree and checks
it by hash.

| Workflow | Builds | Release tag |
|---|---|---|
| `vulkan` | Turnip zip for the Lemon emulator and a KernelSU module | `vulkan-N` |
| `opencl` | KernelSU module with rusticl and the Khronos OpenCL loader | `opencl-N` |

Both run on a push that touches their files, or by hand from the Actions tab.
Each run also pushes its log to `logs-vulkan` or `logs-opencl`.

## Trial mode

A module stays on for one boot. Turn it on again in KernelSU to keep it. If a
boot never completes, it switches itself off and reboots.

## OpenCL notes

- Only 64-bit apps get the new driver. 32-bit stays on the stock one.
- Mesa has no sub-groups on a5xx. `scripts/patch-opencl.py` makes every
  work-item its own sub-group, which the specification allows and OpenCL 3.1
  needs. Code that expects wide sub-groups runs, but gains no speed from them.
- The fork reports OpenCL 2.0 on Android to imitate the vendor driver. The
  module turns that off with `debug.mesa.rusticl.qcom.identity=false`.
