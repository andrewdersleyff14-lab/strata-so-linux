# Strata OS (Linux)

Strata OS is an immutable desktop operating system image based on **Universal Blue / Fedora Atomic (`bootc`)**. The system itself is a signed container image. Apps live in Flatpaks. Updates replace the whole OS image, and the previous image stays available in the GRUB boot menu so you can roll back in one click.

This repository builds two images that share the same Strata desktop layer:

| Target | Image | Use it for |
| --- | --- | --- |
| `vm` | `strata-os-vm` | VirtualBox on Windows, plus Intel/AMD graphics |
| `nvidia` | `strata-os-nvidia` | Andrew's GeForce / RTX / GTX PC, with NVIDIA drivers baked in |

Start in a VM. Install on the real PC only after the VirtualBox test feels right.

- [VirtualBox guide (Windows)](docs/VIRTUALBOX-GUIDE.md)
- [Dual-boot guide (Windows + NVIDIA PC)](docs/DUAL-BOOT-WINDOWS-GUIDE.md)
- [Building images and ISOs](docs/BUILDING.md)
- [Plug in an AI, and see what the OS learned](docs/AI-AND-LEARNING.md)

## How the immutable image works

1. GitHub Actions builds `strata-os-vm` and `strata-os-nvidia` from `ghcr.io/ublue-os/silverblue-main:45`.
2. The finished images are pushed to `ghcr.io/andrewdersleyff14-lab/strata-os-vm:latest` and `ghcr.io/andrewdersleyff14-lab/strata-os-nvidia:latest`.
3. A weekly rebuild picks up Fedora and Universal Blue security patches even when this repository is quiet.
4. An installed machine stages those updates in the background with `bootc-fetch-apply-updates.timer`.
5. The new image becomes active on the next reboot. The previous deployment stays in GRUB. Pin a known-good snapshot with Snapshots or `strata pin`.

`silverblue-nvidia` was retired on 2026-11-07. The NVIDIA image therefore starts from the same `silverblue-main` base and bakes in drivers from `ghcr.io/ublue-os/akmods-nvidia-open:main-45`.

## Desktop

- **Strata command bar** — `Ctrl+K` or `Super+K`. Try `open files`, `open word`, `open mail`, `open pdf`, `open windows apps`, `open steam`, `check for updates`, `create folder Notes`.
- **Office** — ONLYOFFICE Desktop Editors for `.docx`, `.xlsx`, `.pptx`, and PDF editing.
- **Mail** — Thunderbird for Outlook / Microsoft 365, Gmail, and IMAP or Exchange work accounts, plus calendar.
- **PDF** — Papers for reading and annotation, and PDF Arranger for merging, splitting, and reordering pages.
- **Snapshots** — timeline of OS deployments, update, pin, and rollback.
- **Permissions** — Flatseal, so Files, Network, Camera/Mic, and hardware access are toggleable per Flatpak.
- **Grok Bot** — dock shortcut that opens Grok Bot in a standalone browser window.
- **Strata Shield** — antivirus with ClamAV signatures and a local neural-network file-risk scorer.
- **Strata AI** — optional control layer so an AI you choose can operate the OS alongside you. Off until you grant access.
- **Strata Learning** — a small on-device model of habits and system behaviour. Not a chatbot.
- Dark obsidian defaults, a bottom dock, and a short GRUB menu so rollback stays visible.

Useful commands:

```bash
strata status
strata update
strata rollback
strata pin
strata shield status
strata shield scan ~/Downloads
```

## Strata Shield (Antivirus + Neural Network)

Strata Shield is built into both the `vm` and `nvidia` images. It is layered defense, not a promise that every threat will be caught.

1. **ClamAV signatures.** The image installs the Fedora 45 packages `clamav`, `clamav-freshclam`, and `clamd`. Fedora does not ship a unit named `clamav-freshclam.timer`. The packaged periodic updater is `clamav-freshclam-once.timer`, which Strata enables so signatures refresh automatically. Those definitions catch known Linux and Windows malware, including many `.exe` samples, once the first update has downloaded.
2. **Local neural network.** `strata_shield/nn_model.py` is a small on-device multilayer perceptron. It scores static file traits such as entropy, PE/ELF headers, packer markers, double extensions like `.pdf.exe`, and suspicious shell or PowerShell patterns. The result is a 0–100 risk score, a tier (`Clean`, `Suspicious`, or `High Risk`), and plain-English reasons. Weights live in JSON and need no GPU or heavy runtime.
3. **Immutable OS and Flatpak sandboxes.** The system image stays read-only, and desktop apps run in Flatpak sandboxes. Shield watches `~/Downloads` and Bottles data, notifies on risky files, and can quarantine them into `~/.local/share/strata-shield/quarantine` with mode `000`.

Open **Strata Shield** from the dock, or use the command bar: `open antivirus`, `open strata shield`, `scan downloads`.

The neural network is a heuristic trained offline by `scripts/train-shield-nn.py` from curated benign and malicious feature profiles. It is not a cloud model and it is not a substitute for ClamAV. A larger public ONNX malware model can be added later by placing it at `/usr/share/strata-shield/model.onnx` and installing an ONNX runtime. The built-in JSON network remains the default offline engine.

Honest limit: Shield reduces risk. It does not replace keeping Windows-only high-risk software on the Windows side of a dual-boot, and a Clean score is not proof that a file is safe.

## Built-in Office, Mail, and PDF apps

These Flathub apps are preinstalled on both the `vm` and `nvidia` images, or installed on first boot if the image build could not reach Flathub:

- **ONLYOFFICE Desktop Editors** (`org.onlyoffice.desktopeditors`) — Word, Excel, and PowerPoint compatible editing for `.docx`, `.xlsx`, and `.pptx`, plus PDF editing. Open it from the dock as **Office**, or type `open word`, `open excel`, or `open office`.
- **Thunderbird** (`org.mozilla.thunderbird`) — mail and calendar. It can connect to Outlook / Microsoft 365, Gmail, and IMAP or Exchange work accounts. Open it from the dock as **Mail**, or type `open mail` or `open outlook`. Flathub’s current Thunderbird ID is the lowercase `org.mozilla.thunderbird`. The older `org.mozilla.Thunderbird` ID is end-of-life and is not used.
- **Papers** (`org.gnome.Papers`) — fast PDF reading and annotation. Open it from the dock as **PDF**, or type `open pdf`.
- **PDF Arranger** (`com.github.jeromerobert.pdfarranger`) — merge, split, and reorder PDF pages. Type `merge pdf`.

`.docx`, `.xlsx`, and `.pptx` files open in ONLYOFFICE. PDF files open in Papers for reading. Mail links open in Thunderbird.

ONLYOFFICE covers everyday Microsoft Office files. Desktop Microsoft Office, with its Windows-only add-ins and exact corporate templates, still belongs on the Windows side of a dual-boot.

## Running Windows Apps & Games

Strata can run many Windows programs without leaving Linux. Two tools are set up for that:

### Bottles — Windows `.exe` apps

Bottles (`com.usebottles.bottles`) is preinstalled from Flathub, or installed on first boot if the image build could not reach Flathub. Each bottle is an isolated Wine sandbox, so a Windows app stays separate from your Linux apps.

1. Open **Windows Apps** from the dock, or press `Ctrl+K` and type `open windows apps` or `open bottles`.
2. Create a bottle. The **Application** preset is a good default for ordinary `.exe` programs.
3. Use **Run Executable** and pick the Windows installer or `.exe`.
4. After it installs, launch it from that bottle. You can add a desktop shortcut from Bottles if you want it in the app grid.

Bottles is the right place for smaller Windows utilities and many older desktop apps. It is not a full copy of Windows.

### Steam — Windows games through Proton

Steam (`com.valvesoftware.Steam`) is preinstalled from Flathub. The image also includes `steam-devices`, which adds the udev rules controllers need.

1. Open **Steam** from the dock, or type `open steam` in the command bar.
2. Sign in and install the game.
3. Turn on Steam Play / Proton: **Steam → Settings → Compatibility → Enable Steam Play for all other titles**. Pick a Proton version if Steam asks.
4. Install and play. Many Windows-only games run this way on the NVIDIA image.

VirtualBox is fine for trying the desktop. It is a poor place to judge game performance, because the VM does not give Steam the real NVIDIA GPU.

### Honest limits

Keep these on the Windows side of a dual-boot:

- Games that require kernel-level anti-cheat (Easy Anti-Cheat, BattlEye, Vanguard, and similar). Many of those titles refuse to run under Proton.
- Heavy Windows-only business suites such as **Sage Pastel**.
- Desktop Microsoft Office if you need the full Windows Office feature set, add-ins, or work files that only behave correctly in Office on Windows. Everyday `.docx`, `.xlsx`, and `.pptx` files can stay on Strata in ONLYOFFICE.

Use Strata for everyday Linux apps, Office, Mail, and PDF work, Bottles for lighter Windows programs, Steam/Proton for compatible games, and reboot into Windows when a title or suite needs real Windows.

## Repository layout

```
Containerfile.vm          VirtualBox / Intel / AMD image
Containerfile.nvidia      NVIDIA image
build_files/              Shared customization scripts
system_files/             Desktop entries, dconf defaults, helpers
src/strata/               Command parser, Snapshots parser, GTK apps
src/strata_ai/            AI control layer, MCP server, assistant
src/strata_learn/         On-device habit model
.github/workflows/        Image builds, ISO builds, validation
docs/                     VirtualBox and dual-boot guides
```

## License

MIT. See [LICENSE](LICENSE).
