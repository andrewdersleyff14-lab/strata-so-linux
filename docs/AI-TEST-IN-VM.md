# Try the AI controls in a VirtualBox VM

This page is for the ready-made VirtualBox disk. That disk already boots `ghcr.io/andrewdersleyff14-lab/strata-os-vm:ai-test`. You do not need to install from the live ISO, and you do not need to run `bootc switch` before the first test.

Attach the disk with the [VirtualBox guide](VIRTUALBOX-GUIDE.md). Create your own user on first boot. There is no shared default password.

## Confirm the test image

Open Terminal and run:

```bash
bootc status
cat /usr/share/strata/image-info.json
```

`bootc status` should show `strata-os-vm:ai-test`. `image-info.json` should say `"image-tag": "ai-test"`.

## Checklist

1. Open **Strata AI** from the app grid. Click **Switch built-in assistant on**.
2. Press `Ctrl+K`, type `ask create folder AITest`, and press Enter. An approval window should show the assistant name, the action, and the arguments. Click **Deny**. The folder should not be created.
3. Ask again and click **Allow once**. The folder should be created.
4. While an action is running, look for the on-screen indicator with **Stop**. Click **Stop**. The action should end. Run `strata-ai resume` before trying again.
5. Turn on mouse and keyboard control:

```bash
strata-ai input on
```

This asks for admin authentication. Then an allowed AI can try a click. Turn it off afterwards:

```bash
strata-ai input off
```

6. Open **Files** and **Terminal** from the dock. Open **Strata Learning**. The event count should go up. Alt-tab alone should not count as a new launch.
7. On the learning screen, click **Pause**. Open another app. The paused learner should not record it. Click **Erase learned data**.

## Switch images later

The disk is a real bootc install, so updates, rollback, and `bootc switch` work after you have a user account.

To try the normal image:

```bash
sudo bootc switch ghcr.io/andrewdersleyff14-lab/strata-os-vm:latest
sudo reboot
```

To return to the test image:

```bash
sudo bootc switch ghcr.io/andrewdersleyff14-lab/strata-os-vm:ai-test
sudo reboot
```

If a switch is refused, the VM's container signature policy did not accept that image. Stop and keep the current system. Do not disable the signature policy.

`strata update` and the automatic update timer follow the image the VM is currently using.

## If something fails

Collect a secret-free log:

```bash
bootc status > /tmp/strata-ai-test.txt
strata-ai status >> /tmp/strata-ai-test.txt
strata-ai log --limit 50 >> /tmp/strata-ai-test.txt
journalctl --user -u strata-ai-indicator -u strata-learn-watch -u strata-ydotoold --no-pager -n 80 >> /tmp/strata-ai-test.txt
```

Do not paste API keys or the AI token into that file.

## Connect a real MCP client without a paid key

Grant look-only access and copy the token that is shown once:

```bash
strata-ai grant cursor look
```

Then start the local server. This does not need a cloud key:

```bash
strata-ai mcp --client cursor --token THE-TOKEN
```

A client such as the official MCP inspector or SDK can send `initialize`, list tools, and call `os_status`. A changing tool should be refused while the level is **look**.
