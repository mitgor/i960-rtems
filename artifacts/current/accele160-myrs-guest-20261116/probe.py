#!/usr/bin/env python3
"""Boot the local myrs initramfs against native ROM in exploratory QEMU."""
import argparse
import json
from pathlib import Path
import subprocess
import tempfile
import time


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    for name in ('emulator', 'qemu', 'image', 'bios', 'kernel', 'initrd', 'output-dir'):
        ap.add_argument('--' + name, type=Path, required=True)
    ap.add_argument('--seconds', type=float, default=65)
    ap.add_argument('--native-set-mbox', action='store_true',
                    help='reflect only observed native 0x8e completion')
    ap.add_argument('--native-ring-observe', action='store_true',
                    help='stage first exact ring slot and record status without completion')
    ap.add_argument('--native-ring-dma1', action='store_true',
                    help='opt-in bounded native first-ring DMA1 model completion')
    ap.add_argument('--native-ring-mirror', action='store_true',
                    help='strictly mirror observed native first-ring reply to Linux guest')
    ap.add_argument('--native-followup-observe', action='store_true',
                    help='stage and observe first two later guest ring slots')
    args = ap.parse_args()
    if args.native_ring_observe and not args.native_set_mbox:
        ap.error('--native-ring-observe requires --native-set-mbox')
    if args.native_ring_dma1 and not args.native_ring_observe:
        ap.error('--native-ring-dma1 requires --native-ring-observe')
    if args.native_ring_mirror and not args.native_ring_dma1:
        ap.error('--native-ring-mirror requires --native-ring-dma1')
    if args.native_followup_observe and not args.native_ring_mirror:
        ap.error('--native-followup-observe requires --native-ring-mirror')
    output = args.output_dir.resolve()
    if output.exists():
        raise FileExistsError(output)
    output.mkdir(parents=True)
    root = Path(__file__).resolve().parents[3]
    with tempfile.TemporaryDirectory(prefix='accele160-myrs-') as tmp:
        bridge = Path(tmp) / 'bridge.sock'
        with (output / 'emu.log').open('w') as emu_log:
            emulator_command = [
                str(args.emulator.resolve()), str(args.image.resolve()),
                '60000000', '--board-id=11', '--quiet-trace',
                f'--bridge-socket={bridge}']
            if args.native_ring_dma1:
                emulator_command.append('--explore-native-ring-dma1')
            emulator = subprocess.Popen(emulator_command, stdout=emu_log,
                stderr=subprocess.STDOUT)
            try:
                deadline = time.monotonic() + 15
                while not bridge.exists():
                    if emulator.poll() is not None:
                        raise RuntimeError('i960 emulator exited before bridge')
                    if time.monotonic() > deadline:
                        raise TimeoutError('i960 bridge did not appear')
                    time.sleep(0.05)
                command = [
                    'python3', str(root / 'rtems/accele160/emulator/qemu/run_pci_rom.py'),
                    str(args.image.resolve()), '--qemu', str(args.qemu.resolve()),
                    '--bios', str(args.bios.resolve()), '--bridge-socket', str(bridge),
                    '--explore-native-poll', '--trace-live-reply', '--kernel',
                    str(args.kernel.resolve()), '--initrd', str(args.initrd.resolve()),
                    '--kernel-append', 'console=ttyS0 earlyprintk=serial nokaslr',
                    '--memory-mb', '512', '--seconds', str(args.seconds),
                    '--output', str(output / 'rom.json'), '--serial-output',
                    str(output / 'serial.log'), '--qemu-stderr-output',
                    str(output / 'qemu.log')]
                if args.native_set_mbox:
                    command.append('--explore-native-set-mbox')
                if args.native_ring_observe:
                    command.append('--explore-native-ring-observe')
                if args.native_ring_mirror:
                    command.append('--explore-native-ring-mirror')
                if args.native_followup_observe:
                    command.append('--explore-native-followup-observe')
                completed = subprocess.run(command, capture_output=True, text=True,
                                           timeout=args.seconds + 60, cwd=root)
                (output / 'driver.txt').write_text(completed.stdout + completed.stderr)
                if completed.returncode:
                    raise RuntimeError('QEMU probe failed')
            finally:
                emulator.terminate()
                emulator.wait(timeout=5)
    rom = json.loads((output / 'rom.json').read_text())
    serial = (output / 'serial.log').read_text(errors='replace')
    qemu = (output / 'qemu.log').read_text(errors='replace')
    summary = {
        'mailbox_ioctls': [x['ioctl'] for x in rom['mailbox_requests']],
        'native_completions': [x for x in qemu.splitlines() if
                               'native firmware completion' in x],
        'probe_begin': '__MYRS_PROBE_BEGIN__' in serial,
        'probe_end': '__MYRS_PROBE_END__' in serial,
        'module_status': [x for x in serial.splitlines() if
                          'insmod_status=' in x],
        'myrs_driver_bind': any('driver=' in x and '/myrs' in x
                                for x in serial.splitlines()),
        'safe_to_flash': False,
    }
    (output / 'summary.json').write_text(json.dumps(summary, indent=2) + '\n')
    print(json.dumps(summary, indent=2))


if __name__ == '__main__':
    main()
