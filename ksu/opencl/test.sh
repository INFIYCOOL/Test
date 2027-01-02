#!/system/bin/sh
# usage: su -c sh /data/adb/modules/opencl_a509_whyred/test.sh
MODDIR=${0%/*}
OUT=/sdcard/Download/opencl_test.txt
T=/data/local/tmp/a509-cltest
cp "$MODDIR/cltest" $T && chmod 755 $T || { echo "Run this as root (su)"; exit 1; }
export LD_LIBRARY_PATH=/vendor/lib64
{
  echo "phone: $(getprop ro.product.vendor.device), Android $(getprop ro.build.version.release), kernel $(uname -r)"
  # only this module brings that file, so without it the stock driver would be tested
  if [ ! -f /vendor/lib64/libRusticlOpenCL.so ]; then
    echo "NOT APPLIED: the new OpenCL driver is not mounted, nothing was tested."
    echo "Turn the module on, reboot, and run this again right away (trial mode is one boot)."
    [ -e /data/adb/metamodule ] || echo "No metamodule found: KernelSU 3.0+ needs one, e.g. meta-overlayfs."
    exit 1
  fi
  timeout 60 $T || echo "  the driver did not start (exit $?)"
  i=1
  while [ $i -le 12 ]; do
    timeout 60 $T $i
    r=$?
    [ $r -gt 1 ] && echo "  CRASHED or HUNG (exit $r)"
    i=$((i+1))
  done
  echo
  echo "== GPU messages in the kernel log"
  dmesg | grep -iE 'kgsl|adreno' | tail -40
} 2>&1 | tee $OUT
rm -f $T
echo
echo "Saved to Download/opencl_test.txt"
