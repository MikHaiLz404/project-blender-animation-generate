# Python Syntax Check Hook

Add this to `.claude/settings.local.json` under `"hooks"` to auto-validate syntax after every Python edit:

```json
"hooks": {
  "PostToolUse": [
    {
      "matcher": "Write|Edit",
      "hooks": [
        {
          "type": "command",
          "command": "FILE=\"$CLAUDE_TOOL_INPUT_FILE_PATH\"; if [[ \"$FILE\" == *.py ]]; then python3 -m py_compile \"$FILE\" && echo \"[hook] syntax OK: $FILE\" || echo \"[hook] SYNTAX ERROR: $FILE\"; fi",
          "description": "Python syntax check after every .py edit"
        }
      ]
    }
  ]
}
```

## What it does

After any `Write` or `Edit` tool call, if the file ends in `.py`, runs `python3 -m py_compile` on it.
- Passes silently with `[hook] syntax OK: <file>`
- Fails loudly with `[hook] SYNTAX ERROR: <file>` so the error is visible before the next step

## To apply

Open `.claude/settings.local.json` and merge in the `"hooks"` block above.
