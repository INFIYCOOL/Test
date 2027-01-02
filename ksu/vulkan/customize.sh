DEV="$(getprop ro.product.device) $(getprop ro.product.vendor.device)"
case "$DEV" in
  *whyred*|*tulip*) ;;
  *) abort "! This package is for Redmi Note 5 Pro (whyred) and Note 6 Pro (tulip). Found: $DEV" ;;
esac
[ "$ARCH" = "arm64" ] || abort "! arm64 only"
Q=/data/adb/modules/adreno474_whyred
if [ -d "$Q" ] && [ ! -f "$Q/disable" ]; then
  abort "! Turn off the Qualcomm Adreno module and reboot first"
fi

for l in libhardware.so libz.so; do
  found=
  for f in /vendor/lib64/$l /vendor/lib64/vndk-sp/$l /apex/com.android.vndk*/lib64/$l /system/lib64/vndk*/$l; do
    [ -f "$f" ] && found=1
  done
  [ -n "$found" ] || abort "! This ROM has no vendor copy of $l"
done

# Use the file name this ROM's Vulkan loader looks for
TARGET=
for p in ro.hardware.vulkan ro.board.platform ro.hardware ro.product.board; do
  v=$(getprop $p)
  if [ -n "$v" ] && [ -f "/vendor/lib64/hw/vulkan.$v.so" ]; then
    TARGET=vulkan.$v.so
    break
  fi
done
[ -n "$TARGET" ] || abort "! Could not find this ROM's Vulkan driver"
HW="$MODPATH/system/vendor/lib64/hw"
mv "$HW/vulkan.turnip.so" "$HW/$TARGET" || abort "! Could not rename the driver"
ui_print "- Replaces /vendor/lib64/hw/$TARGET (Vulkan only, OpenGL unchanged)"

# KernelSU 3.0 and newer leave module files unmounted without a metamodule
if [ "$KSU" = true ] && [ ! -e /data/adb/metamodule ]; then
  ui_print "! No metamodule found. On KernelSU 3.0 or newer the driver is NOT applied"
  ui_print "! without one: install meta-overlayfs (or similar), reboot, flash this again."
fi

set_perm_recursive "$MODPATH" 0 0 0755 0644

# Give each file and folder the same SELinux label as the ROM's own copy
( cd "$MODPATH/system/vendor" || exit 1
  find . \( -type f -o -type d \) | while read -r f; do
    p=${f#.}
    ctx=$(ls -Zd "/vendor$p" 2>/dev/null | grep -o 'u:object_r:[A-Za-z0-9_]*:s0')
    if [ -z "$ctx" ]; then
      if [ -d "$f" ]; then ctx=u:object_r:vendor_file:s0; else ctx=u:object_r:same_process_hal_file:s0; fi
    fi
    chcon "$ctx" "$f" || exit 1
  done ) || abort "! Could not set SELinux labels"

ui_print "- TRIAL MODE: the driver is on for the next boot only."
ui_print "- If all is well, turn the module back on in your manager to keep it."
ui_print "- Otherwise just reboot to go back to your old driver."
