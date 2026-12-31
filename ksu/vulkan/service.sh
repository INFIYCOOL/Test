MODDIR=${0%/*}
cd "$MODDIR" || exit 0
n=0
until [ "$(getprop sys.boot_completed)" = 1 ]; do
  if [ $n -ge 300 ]; then
    touch disable && rm -f pending tried keep && reboot
    exit 0
  fi
  sleep 2
  n=$((n+2))
done
rm -f pending
# Trial boot: already mounted now, but off from the next reboot
[ -f keep ] || touch disable
