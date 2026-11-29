#!/bin/busybox sh
/bin/busybox mount -t proc proc /proc
/bin/busybox mount -t sysfs sysfs /sys
/bin/busybox mount -t devtmpfs devtmpfs /dev
BASE=$(/bin/busybox cat /base.sha)
TARGET=$(/bin/busybox cat /target.sha)
/bin/busybox echo __UPD1_GUEST_BEGIN__
/bin/upd1_guest stage-crash 3 /target.bin "$BASE" "$TARGET" || /bin/busybox echo __UPD1_GUEST_FAIL_CRASH__
/usr/bin/python3 /opt/upd1/upd1_python_guest.py || /bin/busybox echo __UPD1_GUEST_FAIL_PYTHON__
/bin/busybox echo __UPD1_GUEST_END__
while :; do /bin/busybox sleep 1; done
