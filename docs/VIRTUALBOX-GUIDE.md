# Try Strata OS in VirtualBox on Windows

Use this guide first. The ready-made disk already has Strata installed. You do not need the live ISO for this test.

The live ISOs currently start a live desktop only. They do not contain an installer. Do not expect a live ISO to install Strata onto a disk.

You need:

- A Windows PC with VirtualBox installed
- The CI file **`strata-os-vm-ai-test.vdi`**
- About 15 GB of free disk space for the download, and a VM disk that can grow to 65 GB

GitHub asks you to sign in before the download starts.

## 1. Download the disk

1. Open the GitHub Actions run for **Desktop boot smoke** on the `ai-test` branch.
2. Download the artifact **`strata-os-vm-ai-test-vdi`**.
3. Unzip it. You should see:
   - `strata-os-vm-ai-test.vdi`
   - `strata-os-vm-ai-test.vdi.sha256`
4. Optional: in PowerShell, run `Get-FileHash .\strata-os-vm-ai-test.vdi` and compare it with the checksum file.

## 2. Create the virtual machine

1. Open VirtualBox and click **New**.
2. Name it `Strata OS`.
3. Set **Type** to `Linux` and **Version** to `Fedora (64-bit)`.
4. Give the VM **at least 4 GB of RAM**. 8 GB is more comfortable.
5. On the hard-disk screen, choose **Use an Existing Virtual Hard Disk File**.
6. Click the folder icon, then **Add**, and pick `strata-os-vm-ai-test.vdi`.
7. Select that disk and click **Choose**.
8. Finish creating the VM.
9. Open **Settings** for the new VM and set:
   - **System → Motherboard**: enable **EFI**
   - **System → Processor**: 2 to 4 CPUs
   - **Storage**: the VDI must be attached to a **SATA** controller, not IDE
   - **Display → Screen**: **VMSVGA**, 128 MB video memory
   - **Network**: NAT is fine
10. Leave the optical drive empty. This disk already boots.

## 3. First boot

1. Start the VM.
2. Wait for the first-boot setup screen.
3. Create your own user name and password. There is no shared default password.
4. Sign in with the account you just created.

## 4. Check the desktop

1. Confirm the dock shows Files, Terminal, Office, Mail, PDF, Strata, Snapshots, Strata Shield, Permissions, Windows Apps, Steam, and Grok Bot.
2. Press **Ctrl+K** and try `open files`, `open terminal`, and `open snapshots`.
3. Open Terminal and run:

```bash
bootc status
```

The booted image should be `ghcr.io/andrewdersleyff14-lab/strata-os-vm:ai-test`.

If Office, Mail, PDF, Flatseal, Bottles, or Steam are missing on first login, wait a minute for the first-boot Flathub setup, then sign out and back in. The machine needs network access for that step.

## 5. Updates and rollback

Strata stages OS updates in the background. Reboot the VM to apply a staged update. If something looks wrong after an update:

1. Reboot and open the GRUB menu.
2. Choose the previous Strata deployment.
3. Or open **Snapshots** and click **Roll back**.

To try the AI controls, follow [AI-TEST-IN-VM.md](AI-TEST-IN-VM.md).

## 6. Dual boot

Do not install Strata beside Windows yet. Dual boot is not ready. The live ISO has no installer, and a free-space install has not been proven.
