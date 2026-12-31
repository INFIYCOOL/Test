#!/usr/bin/env bash
# Fetch the three source commits and produce the merged Mesa 26.3.3 tree in $1.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)

FORK=0804065fb08cbaf8c40925248515cdb497b6e8c0     # firebird11/mesa (a5xx work, 26.3.2)
BASE=959338a325b2ef29977b68cd67fd34df39a97093     # upstream point the fork sits on
UPSTREAM=fdf425f62482414d8de33b623f2519819b5cb6a0 # mesa-26.3.3
# Everything outside rusticl/ must be byte-identical to the tree that was tested
WANT=1ac8d4f8f54aaaeea5474ea2234a8a212c5f432c99480fa540fd8fbba7f5a22a

git init -q "$1"
cd "$1"
git fetch -q --depth=1 https://github.com/firebird11/mesa "$FORK" "$BASE"
git fetch -q --depth=1 https://github.com/chaotic-cx/mesa-mirror "$UPSTREAM"
git checkout -q "$FORK"
python3 "$here/merge.py" "$BASE" "$UPSTREAM"
python3 "$here/resolve.py"
git add -A
got=$(git ls-tree -r --full-tree "$(git write-tree)" |
      grep -v 'src/gallium/frontends/rusticl/' | sha256sum | cut -d' ' -f1)
[ "$got" = "$WANT" ] || { echo "source mismatch: $got"; exit 1; }
echo "source ok: Mesa $(cat VERSION)"
