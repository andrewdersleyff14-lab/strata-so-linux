# Plug in an AI, and see what the OS learned

This guide is for using the new AI controls. You do not need to be a programmer.

Strata can let an AI operate the computer **alongside you**. Nothing is switched on until you say so. A second, smaller feature is a habit model that learns from ordinary OS events on this machine.

## What this is, and what it is not

- The **AI control layer** lets an AI you choose open apps, work with files, and, if you allow it, do admin jobs.
- The **built-in assistant** in the command bar (`Ctrl+K` or `Super+K`) uses that same layer.
- The **learning screen** shows a small neural network that watches things like which apps you open and whether the system is under load. It is **not** a chatbot. It does not read your messages, documents, passwords, or browser history.

## How to plug in an AI

1. Open **Strata AI** from the app grid, or press `Ctrl+K` and type `open ai`.
2. Type the name of the AI client you want to allow, for example `cursor` or `claude`.
3. Choose a level:
   - **look** — the AI can see status, files, and the screen, but cannot change anything.
   - **ask** — the AI can request changes, and you confirm each one.
   - **full** — the AI can act, including admin actions, without asking each time.
4. Click **Grant**.
5. Point the AI client at the local MCP server:

```bash
strata-ai mcp --client cursor
```

The client talks to that command. Strata does **not** open a network port.

To use the command-bar assistant, click **Switch built-in assistant on**, then type `ask open files` in the bar.

## Cloud key or local model

- A cloud model uses **your** API key. Store it with:

```bash
strata-ai set-key YOUR-KEY
```

The key goes in the system keyring. It is not baked into the OS image.

- A local model is an optional download. It is **not** on the ISO. Check memory first:

```bash
strata-ai model-check
```

A 4 GB VirtualBox VM should keep using the built-in planner unless you add more RAM.

## How to switch on full control

1. Open **Strata AI**.
2. Grant that client the **full** level.
3. Only do this for an AI you trust. Full control can update the system, change services, and run commands.

Text inside a file, web page, or email **cannot** raise the AI's access. Only you can change the level.

## How to stop an AI

- Press `Ctrl+K` and type `stop ai`, or
- Open **Strata AI** and click **Stop AI now**, or
- Run `strata-ai stop`.

Stop works even if an action is already running. To allow AI again later:

```bash
strata-ai resume
```

The activity log is on the Strata AI screen, or:

```bash
strata-ai log
```

## Snapshots and deleted files

Before a system-level change, Strata tries to pin the current OS deployment so you can roll back the **system**. That rollback does **not** restore personal files you deleted. File deletes go to Trash when possible, so you can recover them from Files.

## See or erase what the neural network learned

1. Open **Strata Learning**, or press `Ctrl+K` and type `open learning`.
2. The screen shows how many events it stored, measured accuracy, and a simple baseline.
3. **Pause** stops new learning. **Erase learned data** deletes the events and weights on this machine.

The model lives in your home folder, so it can keep growing after an OS update.

## Getting this on a machine you already installed

On an installed VM or PC:

```bash
strata update
```

Then reboot. The previous OS stays in GRUB if you need to roll back.

A live-ISO session does not keep changes after shutdown. Boot the new ISO, or install from it, to use these features there.
