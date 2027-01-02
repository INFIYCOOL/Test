[ "$KSU" = true ] || abort "! This module needs KernelSU"
DEV="$(getprop ro.product.device) $(getprop ro.product.vendor.device)"
case "$DEV" in
  *whyred*|*tulip*) ;;
  *) abort "! This package is for Redmi Note 5 Pro (whyred) and Note 6 Pro (tulip). Found: $DEV" ;;
esac
[ "$ARCH" = "arm64" ] || abort "! arm64 only"
[ "$API" -ge 34 ] || abort "! Android 14 or newer only"
[ -f /vendor/lib64/libOpenCL.so ] || abort "! This ROM has no /vendor/lib64/libOpenCL.so to replace"

# Libraries the new driver loads must exist on this ROM
for l in @NEEDED@; do
  found=
  for f in /vendor/lib64/$l /vendor/lib64/vndk-sp/$l /apex/com.android.vndk*/lib64/$l /system/lib64/$l /system/lib64/vndk*/$l /apex/com.android.runtime/lib64/bionic/$l; do
    [ -f "$f" ] && found=1
  done
  [ -n "$found" ] || abort "! This ROM has no copy of $l"
done

# KernelSU 3.0 and newer leave module files unmounted without a metamodule
if [ "$KSU" = true ] && [ ! -e /data/adb/metamodule ]; then
  ui_print "! No metamodule found. On KernelSU 3.0 or newer the driver is NOT applied"
  ui_print "! without one: install meta-overlayfs (or similar), reboot, flash this again."
fi

set_perm_recursive "$MODPATH" 0 0 0755 0644

# Folders take the ROM's label; the libraries must be loadable by apps
( cd "$MODPATH/system/vendor" || exit 1
  find . -type d | while read -r f; do
    ctx=$(ls -Zd "/vendor${f#.}" 2>/dev/null | grep -o 'u:object_r:[A-Za-z0-9_]*:s0')
    chcon "${ctx:-u:object_r:vendor_file:s0}" "$f" || exit 1
  done || exit 1
  find . -type f | while read -r f; do
    chcon u:object_r:same_process_hal_file:s0 "$f" || exit 1
  done ) || abort "! Could not set SELinux labels"

ui_print "- OpenCL for 64-bit apps becomes Mesa 26.3.3. 32-bit stays stock."
ui_print "- After reboot, check it: su -c sh /data/adb/modules/opencl_a509_whyred/test.sh"
ui_print "- UNTESTED on a phone. Camera features that use OpenCL may misbehave."
ui_print "- TRIAL MODE: on for the next boot only. Turn it on again to keep it."
