MODDIR=${0%/*}
cd "$MODDIR" || exit 0
if [ -f pending ]; then
  # The last boot with this driver never finished: switch off and boot clean
  touch disable && rm -f pending tried keep && reboot
  exit 0
fi
# Running again after a trial means the user turned the module back on
[ -f tried ] && touch keep
touch pending tried
