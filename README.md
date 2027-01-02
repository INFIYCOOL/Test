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
- a5xx compute comes from upstream Mesa's development branch (27.0), which is
  newer than 26.3: `patches/opencl-a5xx-upstream.patch`. It brings compute-only
  contexts (without them the platform showed up with no device), real global
  atomics (also used by `printf`), global load/store and many a5xx fixes. It is
  used by the OpenCL build only; Vulkan is built without it.
- OpenCL programmed the memory bank layout (highest bank bit) with the value of
  another chip (msm8996), which can corrupt images on the 509. The series asks
  the kernel for it, with a KGSL case added here. Turnip already did this.

## Patches

| File | Used by | What |
|---|---|---|
| `patches/mesa-26.3.4-fixes.patch` | both | NIR and SPIR-V fixes queued for 26.3.4 |
| `patches/opencl-a5xx-upstream.patch` | OpenCL | upstream a5xx work not in 26.3 |
| `patches/vulkan-a5xx-clear.patch` | Vulkan | `vkCmdClearAttachments` in layered and multiview passes, and during transform feedback |

## Installing

Flash the `KSU` zip in KernelSU and reboot. KernelSU 3.0 and newer need a
metamodule (for example `meta-overlayfs`) or the driver is not applied.

## Checking a phone

    su -c sh /data/adb/modules/opencl_a509_whyred/test.sh

runs `test/cltest.c` one case per process and saves the results to
`Download/opencl_test.txt`. It says `NOT APPLIED` if the stock driver is still in
place. Run it on the first boot after flashing: trial mode is one boot.
