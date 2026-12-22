# Plug in an AI, and see what the OS learned

This guide is for using the AI controls. You do not need to be a programmer.

Strata can let an AI operate the computer **alongside you**. Nothing is switched on until you say so. A second, smaller feature is a habit model that learns from ordinary OS events on this machine.

## What this is, and what it is not

- The **AI control layer** lets an AI you choose open apps, work with files, and, if you allow it, do admin jobs.
- The **built-in assistant** in the command bar (`Ctrl+K` or `Super+K`) uses that same layer.
- Without a cloud key, the assistant is a **basic** one-step planner. With your key it can take a few steps, still under your permission level.
- The **learning screen** shows a small neural network of habits and system behaviour. It is **not** a chatbot. It stores app ids and times, not window titles, typed text, file contents, or URLs.

## How to plug in an AI

1. Open **Strata AI** from the app grid, or press `Ctrl+K` and type `open ai`.
2. Type the name you will use for that client, for example `cursor`.
3. Choose a level:
   - **look** — the AI can see status, files, and the screen, but cannot change anything.
   - **ask** — each change shows a desktop dialog: which AI, which action, and the exact arguments. **Allow once** or **Deny**. Closing the dialog, waiting too long, or having no screen counts as Deny.
   - **full** — the AI can act, including admin actions, without asking each time.
4. Click **Grant**. Copy the token that appears. The AI needs that token. A client cannot get another client's access just by claiming its name.
5. Point the AI client at:

```bash
strata-ai mcp --client cursor --token THE-TOKEN
```

The client talks over local stdio using MCP newline-delimited JSON. Strata does **not** open a network port.

The token stops a different program from using `--client cursor` without the secret. It does **not** protect you if you paste the token into a chat, or if an AI with full terminal access can read files you left lying around.

To use the command-bar assistant, switch it on in Strata AI, then type `ask open files`.

## Cloud key or local model

- Store your cloud API key with `strata-ai set-key YOUR-KEY`. It goes in the system keyring, not the OS image.
- A local model is an optional download, not on the ISO. Check memory with `strata-ai model-check`. A 4 GB VM should keep the basic planner.

## Full control

Grant **full** only to an AI you trust. Full control can update the system, change services, and run commands.

An AI cannot raise its own level through a tool. Grants are changed only by you, through Strata AI or `strata-ai grant`, which asks for admin authentication on the installed system.

If you give an AI **full terminal access**, it can still do a lot as your user: delete your files, run programs, and try to interfere with user-owned files. It should not be able to rewrite the root-owned grant store. OS rollback does not restore deleted personal files.

## How to stop an AI

- Press `Ctrl+K` and type `stop ai`, or
- Use the on-screen **Stop** indicator while an AI is acting, or
- Open **Strata AI** and click **Stop AI now**, or
- Run `strata-ai stop`.

Stop asks a running command and its child processes to exit, then force-kills that process group. If an action already started a **pkexec** admin helper, that privileged child may keep running until it finishes or you authenticate and stop it yourself. Strata cannot always kill a root process from your user session.

Resume later with `strata-ai resume`.

## Mouse, keyboard, and screenshots

Desktop input is **off** until you run `strata-ai input on`. Then the AI can click, type, press keys, and scroll through `ydotool`, if that daemon can reach the virtual input device. GNOME Wayland may still block some injection.

Screenshots use `gnome-screenshot` or the GNOME Shell screenshot service that ships with the image.

## Snapshots and deleted files

Before a system-level change, Strata tries to pin the current OS deployment. That rollback does **not** restore personal files. Deletes go to Trash when possible.

## See or erase what the neural network learned

1. Open **Strata Learning**.
2. The screen shows events, measured accuracy, and a baseline scored on the same held-out examples.
3. **Pause** stops recording and training. **Erase learned data** deletes the learned files on this machine.

Unusual-behaviour checks learn typical load for this PC after enough samples. Until then they use simple high-load limits.

## Getting this on a machine you already installed

```bash
strata update
```

Then reboot. The previous OS stays in GRUB.

A live-ISO session does not keep changes after shutdown. Boot the new ISO, or install from it.
