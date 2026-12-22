# Dual-boot Strata OS alongside Windows

**Dual boot is not ready.** Do not install Strata beside Windows yet.

The live ISOs start a live desktop only. They do not contain an installer. A free-space install beside Windows has not been proven, and existing partitions have not been shown to stay unchanged.

Use the [VirtualBox guide](VIRTUALBOX-GUIDE.md) and the ready-made `strata-os-vm-ai-test.vdi` disk to try Strata without touching the Windows disk.

## What is not ready

- There is no graphical installer on `strata-os-vm.iso` or `strata-os-nvidia.iso`.
- There is no proven way to install into free space beside Windows.
- There is no proven external-drive install.
- NVIDIA Secure Boot steps below are for a later installed system. They are not a reason to install now.

## If you only want to look at the live desktop

You can still boot a live ISO to look around. Nothing is installed, and removing the ISO leaves the VM or PC with no Strata system on disk.

1. Write the ISO to a USB stick, or attach it to a VM.
2. Boot it in UEFI mode.
3. Choose the live entry. If the screen stays black, reboot and choose Basic Graphics.
4. Shut down when finished. Do not expect an installer on the desktop.

## Later, after an installer has passed its tests

These notes stay here so the intended dual-boot shape is clear. Do not follow them until this page says dual boot is ready.

- Keep a current backup of important Windows files.
- Save the BitLocker recovery key if BitLocker is on.
- Turn off Fast Startup.
- Shrink Windows only if you have a backup, and leave the new space unallocated.
- The installer must show the target disk clearly before anything is erased.
- Existing Windows partitions must stay untouched.
- A full-disk wipe of the Windows disk is never the dual-boot path.

## NVIDIA Secure Boot (MOK)

This applies only after Strata is installed on the NVIDIA PC. The NVIDIA image ships signed drivers. If Secure Boot is enabled:

1. Boot into Strata OS.
2. Open Terminal and run:

   ```bash
   strata enroll-mok
   ```

3. Choose a one-time password when `mokutil` asks.
4. Reboot. A blue **MOK Manager** screen should appear.
5. Choose **Enroll MOK**, then **Continue**, then **Yes**, and enter that password.
6. After Strata starts, run `nvidia-smi` in Terminal. It should list the GeForce / RTX / GTX card.

If Secure Boot is off, you can skip MOK enrollment.
