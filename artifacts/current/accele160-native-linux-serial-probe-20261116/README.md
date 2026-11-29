# Native image, Alpine serial probe, 2026-11-16

The five-reply native image booted Alpine Linux 3.24.4 x86-64 through the saved x86 option ROM and the exploratory i960/QEMU bridge. The [gate](native-linux-gate.json) passed all five native ROM completions and reached a root serial shell. The [complete console transcript](native-linux-serial.log) shows Linux enumerating `0000:00:05.1` as PCI `[1069:0050]`. Its `/sys/bus/pci/devices/0000:00:05.1/driver` link is absent; `lsmod` contains no `myrs`; the filtered `dmesg` has PCI enumeration but no `myrs` attach. This Alpine ISO does not contain `lspci`, so the PCI identity and driver binding were read from sysfs.

A [second transcript](../accele160-native-linux-serial-probe-modules-160s-20261116/native-linux-serial.log) confirms `find /lib/modules -iname '*myrs*'` returned no module. That run reached the check but expired before its final marker; its gate is incomplete. The combined [summary](driver-probe-summary.json) preserves both facts. Because the guest kernel lacks `myrs`, this run cannot determine whether the native firmware would satisfy Linux's driver initialization. A suitable guest kernel or module is needed for that test.

The guest image, card, and ISP behavior are all emulated. No physical card was accessed; this is not flash clearance.
