#!/bin/sh
set -eu
# Docker creates private device nodes in /dev. Never change a bind-mounted device.
for dev in /dev/uhid /dev/uinput; do
  test "$(stat -c %d "$dev")" = "$(stat -c %d /dev)"
  chgrp 3555 "$dev"
  chmod 660 "$dev"
done
exec setpriv --reuid=1000 --regid=1000 --groups=71,3555 bash /opt/retro/start.sh
