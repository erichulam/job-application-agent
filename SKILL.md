---
name: browser-control
description: Control real Chrome browser via AppleScript + JS injection. Navigate pages, extract DOM, fill forms, click buttons, take screenshots, and interact with ATS platforms (Workday, Greenhouse, Lever, iCIMS, LinkedIn Easy Apply, etc.)
---

# Browser Control Skill

Control the user's real Chrome browser to navigate websites, extract page content, fill forms, click elements, and automate browser interactions — all via AppleScript + JavaScript injection (no Selenium/Playwright dependency).

## Setup

The skill files live at: `~/ai-assistant/job-agent-public/`

- `job_agent.py` — main CLI entry point (all commands)
- `chrome_helpers.py` — low-level Chrome interaction utilities

**Requirements:** macOS with Google Chrome. No pip dependencies needed (uses only stdlib).

Chrome must be running. No special flags or extensions required.

## Core Commands

All commands output JSON to stdout. Run via:
```bash
python3 ~/ai-assistant/job-agent-public/job_agent.py <command> [args]
```

### Navigation & Page Reading

| Command | Description |
|---------|-------------|
| `navigate <url>` | Navigate Chrome to a URL, wait for load |
| `extract_page` | Extract structured DOM: forms, buttons, headings, errors, progress. Auto-detects iframes (iCIMS, Greenhouse) |
| `screenshot [--name NAME]` | Take screenshot, saved to `screenshots/` |
| `get_url` | Get current page URL |
| `get_page_text` | Get all visible text (first 5000 chars) |
| `wait_for_load [--timeout 15]` | Wait for page to finish loading |
| `detect_ats` | Detect ATS platform (Workday, Greenhouse, Lever, iCIMS, Phenom, LinkedIn, etc.) |

### Form Interaction

| Command | Description |
|---------|-------------|
| `type_field <selector> <value>` | Type into input/textarea. Uses native setter + execCommand fallback for React/Phenom compatibility |
| `clear_field <selector>` | Clear a form field |
| `click_selector <selector>` | Click element by CSS selector |
| `click_text <text>` | Click button/link by visible text |
| `select_option <selector> <value>` | Select dropdown option (exact + fuzzy match) |
| `scroll <up\|down> [amount]` | Scroll the page |
| `scroll_to <selector>` | Scroll element into view |
| `radio_select <name> <value>` | Select a radio button by name and value |
| `checkbox <selector> <check\|uncheck>` | Check or uncheck a checkbox |
| `get_field_value <selector>` | Read current value of a form field |
| `upload_file <selector> <file_path>` | Upload a file to a file input |

### LinkedIn Easy Apply

| Command | Description |
|---------|-------------|
| `linkedin_extract_dialog` | Extract all fields from the Easy Apply dialog |
| `linkedin_type_combobox <selector> <text>` | Fill LinkedIn typeahead/combobox fields character-by-character |
| `linkedin_click_radio <label_text>` | Click radio button by label text in dialog |
| `linkedin_dismiss_save <save\|discard>` | Handle the "Save application?" prompt |

### Utilities

| Command | Description |
|---------|-------------|
| `wake_screen` | Wake macOS screen and bring Chrome to front |
| `keep_awake [--duration 1800]` | Prevent screen sleep (default 30 min) |

## Typical Workflow

1. **Navigate** to the target page:
   ```bash
   python3 ~/ai-assistant/job-agent-public/job_agent.py navigate "https://example.com/apply"
   ```

2. **Extract** the page structure to understand what's on screen:
   ```bash
   python3 ~/ai-assistant/job-agent-public/job_agent.py extract_page
   ```
   This returns all form fields with their selectors, labels, types, and current values.

3. **Fill fields** using the selectors from extract_page:
   ```bash
   python3 ~/ai-assistant/job-agent-public/job_agent.py type_field "#firstName" "John"
   python3 ~/ai-assistant/job-agent-public/job_agent.py select_option "#country" "United States"
   ```

4. **Click** to proceed:
   ```bash
   python3 ~/ai-assistant/job-agent-public/job_agent.py click_text "Next"
   ```

5. **Screenshot** if you need to verify visual state:
   ```bash
   python3 ~/ai-assistant/job-agent-public/job_agent.py screenshot --name "step2"
   ```

## Key Design Decisions

- **AppleScript + JS injection** — works with the user's real Chrome profile (logged-in sessions, cookies, extensions all preserved). No separate browser instance needed.
- **extract_page is the primary "eyes"** — returns structured JSON of all interactive elements with CSS selectors ready to use in subsequent commands.
- **iframe auto-detection** — extract_page automatically finds and extracts from ATS iframes (iCIMS, Greenhouse).
- **React-compatible typing** — type_field uses native property setter + event dispatch that works with React, Angular, and vanilla forms. Falls back to execCommand for stubborn fields (Phenom).
- **Human-like delays** — random delays between actions to avoid detection.

## Notes

- All selectors should be CSS selectors (e.g., `#id`, `.class`, `[name="field"]`, `[data-automation-id="firstName"]`)
- For LinkedIn Easy Apply, use the `linkedin_*` commands which handle the dialog context automatically
- If Chrome is unresponsive, try `wake_screen` first
- The `detect_ats` command helps choose the right interaction strategy for different platforms
