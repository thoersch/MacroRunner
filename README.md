# M&M Macro Runner

## Setup

```
pip install pywin32
python macro_runner.py
```

## Fixing input issues — read this first

### Step 1: Use "Pick manually" instead of Auto-detect
Auto-detect only searches for windows with "monsters" or "mnm" in the title.
If the game window title is different, it won't find it. Click "Pick manually…"
to see every open window and select the exact one.

### Step 2: Use the "Send test keystroke" button
Before running a macro, click "Send test keystroke (key 5) to target".
Watch the debug log at the bottom — it will tell you:
  - Whether focus was successfully granted
  - The hwnd of your target vs the actual foreground window

If the log says "focus granted: False", see Step 3.

### Step 3: Run as Administrator
Right-click macro_runner.py → "Run as administrator" (or run the terminal
as admin). Windows blocks focus-stealing from unprivileged processes.
This is the most common fix.

### Step 4: Use Windowed or Fullscreen Windowed mode
Exclusive fullscreen mode can intercept all input at the driver level,
preventing injection. Switch the game to "Windowed" or "Borderless Windowed"
in the display settings.

### Step 5: Check the debug log
The dark debug panel at the bottom of the Runner tab shows exactly what
the input engine is doing. Look for lines starting with [input].

---

## Tabs

### Runner
- Pick target window (auto-detect or manually)
- Test keystroke button to verify input works
- Start/Stop macro
- Live step highlighting, loop counter, debug log

### Editor
- Create / rename / delete macros
- Add / edit / reorder / delete steps
- Step types: Press Key, Type Text, Chat Command, Delay
- Key 5 interval per macro (0 = disabled)
- Auto-saves to macros.json

## Step types

| Type         | Description                                         |
|--------------|-----------------------------------------------------|
| Press Key    | Single keypress: 2, enter, space, escape, f1 … f12 |
| Type Text    | Types a string character by character               |
| Chat Command | Enter → type command → Enter                        |
| Delay        | Wait N milliseconds                                 |
