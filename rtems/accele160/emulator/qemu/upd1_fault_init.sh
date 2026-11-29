#!/bin/busybox sh
/bin/busybox mount -t proc proc /proc
/bin/busybox mount -t sysfs sysfs /sys
/bin/busybox mount -t devtmpfs devtmpfs /dev
CASE=
for part in $(/bin/busybox cat /proc/cmdline); do
    case "$part" in upd1_case=*) CASE=${part#upd1_case=} ;; esac
done
/bin/busybox echo "__UPD1_FAULT_BEGIN__ case=$CASE"
if [ "$CASE" = pending ]; then
    /usr/bin/python3 /opt/upd1/upd1_fault_guest.py pending || /bin/busybox echo __UPD1_FAULT_FAIL__
elif [ "$CASE" = active ]; then
    /usr/bin/python3 /opt/upd1/upd1_fault_guest.py corrupt || /bin/busybox echo __UPD1_FAULT_FAIL__
    /usr/bin/python3 /opt/upd1/upd1_fault_guest.py interrupt || /bin/busybox echo __UPD1_FAULT_FAIL__
    /usr/bin/python3 /opt/upd1/upd1_fault_guest.py recover || /bin/busybox echo __UPD1_FAULT_FAIL__
else
    /bin/busybox echo __UPD1_FAULT_FAIL__
fi
/bin/busybox echo __UPD1_FAULT_END__
while :; do /bin/busybox sleep 1; done
