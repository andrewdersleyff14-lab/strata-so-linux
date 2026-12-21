# Try Strata OS in VirtualBox on Windows

Use this guide first. A VM lets you test Strata OS without touching the Windows disk.

You need:

- A Windows PC with VirtualBox installed
- The **`strata-os-vm.iso`** file (not the NVIDIA ISO)
- About 40 GB of free disk space

## 1. Create the virtual machine

1. Open VirtualBox and click **New**.
2. Name it `Strata OS`.
3. Set **Type** to `Linux` and **Version** to `Fedora (64-bit)`.
4. Give the VM **at least 4 GB of RAM**. 8 GB is more comfortable.
5. Create a virtual hard disk of **40 GB** (VDI, dynamically allocated is fine).
6. Open **Settings** for the new VM and set:
   - **System → Processor**: 2 to 4 CPUs
   - **System → Motherboard**: enable **EFI**
   - **Display → Screen**: **VMSVGA**, 128 MB video memory, 3D acceleration optional
   - **Storage**: attach `strata-os-vm.iso` to the optical drive
   - **Network**: NAT is fine for a first test

The VM image includes VirtualBox guest additions and `spice-vdagent`, so display resize and clipboard sharing work after the guest tools start.

## 2. First boot

1. Start the VM.
2. At the Strata live menu, choose **Strata OS (VM) Live**.
3. If the screen stays black, reboot and choose **Strata OS (VM) Live (Basic Graphics)**.
4. Try the live desktop before installing:
   - Press **Ctrl+K** or **Super+K** to open the command bar
   - Type `open files`, `open terminal`, `open snapshots`
   - Open **Snapshots** from the dock and look at the deployment timeline
5. When you are ready, use the live desktop installer to install Strata onto the **virtual disk only**. Do not point a VM install at a real Windows disk.

Create your user account when the installer asks. After the install finishes, shut down, remove the ISO from the virtual optical drive, and boot the VM from the virtual disk.

## 3. After install

1. Sign in.
2. Confirm the dock shows Files, Terminal, Office, Mail, PDF, Strata, Snapshots, Strata Shield, Permissions, Windows Apps, Steam, and Grok Bot.
3. Press **Ctrl+K** and try:
   - `open word`
   - `open excel`
   - `open mail`
   - `open outlook`
   - `open pdf`
   - `merge pdf`
   - `open permissions`
   - `check for updates`
   - `open antivirus`
   - `scan downloads`
   - `open windows apps`
   - `open steam`
   - `create folder Test`
   - `new note Hello`
4. In VirtualBox, resize the VM window. The guest display should follow. Shared clipboard needs **Devices → Shared Clipboard → Bidirectional**.

If Office, Mail, PDF, Flatseal, Bottles, or Steam are missing on first login, wait a minute for the first-boot Flathub setup, then sign out and back in. The machine needs network access for that step.

## 4. Windows apps and games in the VM

- **Bottles** can install lighter Windows `.exe` apps inside the VM. Performance will be modest.
- **Steam** can sign in, but VirtualBox does not give the guest Andrew's real NVIDIA GPU. Use the VM to confirm Steam opens. Judge game performance later on the NVIDIA dual-boot install.
- Everyday Word, Excel, and PowerPoint files open in ONLYOFFICE. Desktop Microsoft Office, with Windows-only add-ins, stays on Windows.
- Games with kernel anti-cheat and Sage Pastel stay on Windows.

## 5. Updates and rollback

Strata stages OS updates in the background. Reboot the VM to apply a staged update. If something looks wrong after an update:

1. Reboot and open the GRUB menu (it stays visible for a few seconds).
2. Choose the previous Strata deployment.
3. Or open **Snapshots** and click **Roll back**.

## 6. When the VM feels right

Continue with the [dual-boot guide](DUAL-BOOT-WINDOWS-GUIDE.md) and the **`strata-os-nvidia.iso`** file.
