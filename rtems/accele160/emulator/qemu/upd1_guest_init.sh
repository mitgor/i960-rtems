#!/bin/busybox sh
/bin/busybox mount -t proc proc /proc
/bin/busybox mount -t sysfs sysfs /sys
/bin/busybox mount -t devtmpfs devtmpfs /dev
BASE=$(/bin/busybox cat /base.sha)
TARGET=$(/bin/busybox cat /target.sha)
/bin/busybox echo __UPD1_GUEST_BEGIN__
/bin/upd1_guest stage-crash 3 /target.bin "$BASE" "$TARGET" || /bin/busybox echo __UPD1_GUEST_FAIL_CRASH__
/bin/upd1_guest abort || /bin/busybox echo __UPD1_GUEST_FAIL_ABORT1__
/bin/upd1_guest stage 256 /target.bin "$BASE" "$TARGET" || /bin/busybox echo __UPD1_GUEST_FAIL_STAGE__
/bin/upd1_guest abort || /bin/busybox echo __UPD1_GUEST_FAIL_ABORT2__
/bin/busybox echo __UPD1_GUEST_END__
while :; do /bin/busybox sleep 1; done
