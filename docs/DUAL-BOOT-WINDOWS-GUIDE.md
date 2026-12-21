# Dual-boot Strata OS alongside Windows

This guide installs **Strata OS NVIDIA** next to Windows on Andrew's GeForce / RTX / GTX PC. Test the VM image first with the [VirtualBox guide](VIRTUALBOX-GUIDE.md).

You need:

- The **`strata-os-nvidia.iso`** file
- An 8 GB or larger USB stick
- A current backup of important Windows files
- The BitLocker recovery key, if BitLocker is on

Installing an operating system can destroy data if the wrong disk or partition is chosen. Read each screen before you click Install.

## 1. Check BitLocker and Fast Startup

1. In Windows, open **Settings → Privacy & security → Device encryption** or search for **BitLocker**.
2. If BitLocker or device encryption is on, save the recovery key somewhere outside this PC (Microsoft account, printout, or USB). You may need it after firmware or bootloader changes.
3. Turn off **Fast Startup**: **Control Panel → Power Options → Choose what the power buttons do → Change settings that are currently unavailable → uncheck Turn on fast startup**.
4. If you plan to shrink the Windows partition, you can leave BitLocker on only if you have the recovery key. Decrypting first is simpler.

## 2. Shrink the Windows partition

1. Right-click Start and open **Disk Management**.
2. Right-click the Windows `C:` partition and choose **Shrink Volume**.
3. Leave at least **80 GB** of unallocated space for Strata if you can. 40 GB is a bare minimum.
4. Do **not** format the new unallocated space. The Strata installer will use it.

If Windows cannot shrink far enough, reboot and try again after a disk cleanup, or use a second internal drive for Strata.

## 3. Write the ISO to USB

Use either tool:

### Rufus

1. Insert the USB stick. This **erases** the stick.
2. Open Rufus, select the stick, and select `strata-os-nvidia.iso`.
3. Partition scheme: **GPT**. Target system: **UEFI**.
4. Write mode: **DD Image** if Rufus asks. Hybrid bootc ISOs usually need DD mode.
5. Start, then eject the stick when Rufus finishes.

### Ventoy

1. Install Ventoy onto the USB stick once.
2. Copy `strata-os-nvidia.iso` onto the Ventoy data partition.
3. Boot the stick and pick the Strata ISO from the Ventoy menu.

## 4. Boot the USB stick

1. Reboot and open the firmware boot menu (often `F12`, `F10`, `Esc`, or `Del`).
2. Choose the USB stick in **UEFI** mode.
3. At the Strata menu, pick **Strata OS (NVIDIA) Live**.
4. If the screen is black, reboot and pick **Basic Graphics**, then install and fix drivers after first boot.

## 5. Install beside Windows

1. From the live desktop, start the installer.
2. Choose the disk that already has Windows.
3. Prefer **manual partitioning** for a shared Windows disk:
   - Keep the existing EFI System Partition. Do **not** format it.
   - Use the unallocated space you created in Disk Management for Strata.
   - Strata needs a `/boot` partition (about 2 GB, ext4) and a Btrfs root if the installer asks for those mounts.
4. Do **not** choose a full-disk wipe. That would erase Windows.
5. Finish the install, remove the USB stick, and reboot.

If the installer only offers automatic whole-disk install, stop and do not continue on the Windows disk. Use a spare drive, or install only after the live ISO shows a manual / free-space option.

## 6. NVIDIA Secure Boot (MOK)

The NVIDIA image ships signed drivers. If Secure Boot is enabled:

1. Boot into Strata OS.
2. Open Terminal and run:

   ```bash
   strata enroll-mok
   ```

3. Choose a one-time password when `mokutil` asks.
4. Reboot. A blue **MOK Manager** screen should appear.
5. Choose **Enroll MOK**, then **Continue**, then **Yes**, and enter that password.
6. After Strata starts, run `nvidia-smi` in Terminal. It should list the GeForce / RTX / GTX card.

If Secure Boot is off, you can skip MOK enrollment. Leaving Secure Boot on is fine after the key is enrolled.

## 7. Pick Strata OS or Windows at boot

After install, the firmware may still boot Windows first.

1. If Windows starts immediately, reboot and open the firmware boot menu. Choose the Strata / Fedora / GRUB entry, or move it above Windows Boot Manager.
2. The GRUB menu lists Strata OS. Previous Strata deployments stay there for rollback.
3. To add a Windows entry to GRUB if it is missing, open Terminal in Strata and run:

   ```bash
   sudo grub2-mkconfig -o /boot/grub2/grub.cfg
   ```

   If that path does not exist, use the firmware boot menu to switch systems. That is a safe fallback.

## 8. First Strata session on the real PC

1. Sign in.
2. Press **Ctrl+K** and try `open word`, `open mail`, `open pdf`, `open snapshots`, `open permissions`, `open antivirus`, `open windows apps`, and `open steam`.
3. Open **Office** for `.docx`, `.xlsx`, and `.pptx` files, **Mail** for Outlook or other email, and **PDF** to read documents.
4. Open **Steam**, sign in, and enable **Steam Play / Proton** under **Settings → Compatibility**.
5. Open **Windows Apps** (Bottles) for lighter `.exe` programs.

## 9. What stays on Windows

Keep these on the Windows boot entry:

- Games that require kernel anti-cheat
- Sage Pastel and similar Windows-only business suites
- Desktop Microsoft Office when you need the full Windows Office environment, add-ins, or files that only behave correctly in Office on Windows

ONLYOFFICE on Strata handles everyday `.docx`, `.xlsx`, and `.pptx` files. Bottles and Proton cover many lighter apps and games. They do not replace Windows for those cases.

## 10. If something goes wrong

- **Windows will not boot:** use the firmware boot menu and pick **Windows Boot Manager**. Have the BitLocker recovery key ready.
- **Strata will not boot after an update:** in GRUB, pick the previous Strata deployment, or boot the live USB.
- **Black screen on NVIDIA:** boot the Basic Graphics ISO entry, then confirm `nvidia-smi` after MOK enrollment.
- **Need to undo the dual-boot:** boot Windows, restore the Windows bootloader from recovery media if needed, and delete the Strata partitions only after you are sure Windows starts.
