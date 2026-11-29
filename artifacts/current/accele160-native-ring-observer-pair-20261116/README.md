# Paired native first-ring observer gate

`receipt.json` is produced by `rtems/accele160/emulator/qemu/verify_native_ring_observer.py` from the old six-request image and the new feature-gated read-only observer image. Both runs use the opt-in QEMU setup and ring-observation bridge. It reads the Linux guest's exact 64-byte first GET_CTLR_INFO slot, stages those bytes at the negotiated guest DMA address in the i960 model, and sends local inbound doorbell bit 4 for the guest's IDB `0x10`.

The old image reports zeros at native report words 36–44. The observer image reports marker `RNG1`, state 2, FNV-1a digest matching the 64-byte guest slot, the unchanged command-ring cursor, the output DMA address, length 1004, ID 1, seen bit 4, and zero ring completions. The gate also checks that the model slot and guest slot match byte for byte, and that neither image changes the slot, first status entry, output buffer, or guest memory. Neither image posts an outbound completion.

The old/new full logs are in `../accele160-native-ring-observer-old-six-20261116/` and `../accele160-native-ring-observer-new-20261116/`. Their dynamic guest DMA output addresses differ between runs. This is offline model evidence only, not a physical card or flash-readiness test.

Both paired runs used QEMU binary SHA-256 `ab5402e5d861e91b908a453e6324d4a84a74087b362ec03229c72bc0551a1598` and i960 emulator SHA-256 `eef893d29440bcab66f88e511c3f4d4fdcce4cfcee75bd0328fb3030d177e0be`.
