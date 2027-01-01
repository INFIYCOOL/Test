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
- a5xx needs three driver changes in `scripts/patch-opencl.py` to work at all:
  it refused compute-only contexts (the platform showed up with no device), it
  crashed on an unbound global buffer slot, and it had no global atomics (also
  used by `printf`). Atomics go through a buffer window in SSBO slot 23 that
  covers the 4 GiB region of the first global buffer.

## Checking a phone

    su -c sh /data/adb/modules/opencl_a509_whyred/test.sh

runs `test/cltest.c` one case per process and saves the results to
`Download/opencl_test.txt`.
