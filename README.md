# Job Application Agent -- Automated Job Applications via Claude Code

An AI-powered job application automation system that uses [Claude Code](https://docs.anthropic.com/claude-code) to control Google Chrome and fill out job applications on your behalf. The agent reads your profile, navigates to job listings, detects the ATS platform, fills forms with your information, uploads your resume, and submits applications -- all while you watch.

## Features

- **Fully automated job applications** -- navigates, fills forms, uploads resumes, submits
- **13+ ATS platforms supported** -- Greenhouse, Workday, Lever, Ashby, iCIMS, LinkedIn Easy Apply, and more
- **LinkedIn Easy Apply** -- handles the multi-step dialog including comboboxes and radio buttons
- **Smart resume routing** -- automatically selects the right resume version based on role level
- **Duplicate detection** -- checks application log before applying to avoid double-applications
- **Cross-platform dedup** -- tracks applications across LinkedIn, Indeed, and external portals
- **Session tracking** -- persists state between Claude Code conversations (apps today, rate limits, etc.)
- **Rate limit handling** -- automatically switches to external portal applications when LinkedIn limits Easy Apply
- **Job queue** -- save jobs for later processing (useful for external portal applications)
- **React/Angular compatible** -- form filling works with modern JS frameworks, not just vanilla HTML
- **Human-like delays** -- random pauses between actions to reduce detection risk
- **Screen management** -- prevents macOS screen sleep during long sessions
- **Zero dependencies** -- uses only Python standard library + macOS built-in tools

## Architecture

```
                    +-------------------+
                    |   Claude Code     |
                    |   (AI Decision    |
                    |    Making)        |
                    +--------+----------+
                             |
                    Reads guide, calls CLI commands
                             |
                    +--------v----------+
                    |   job_agent.py    |
                    |   (CLI Toolkit)   |
                    +--------+----------+
                             |
                    +--------v----------+
                    | chrome_helpers.py |
                    | (AppleScript +    |
                    |  JS Injection)    |
                    +--------+----------+
                             |
                    +--------v----------+
                    |  Google Chrome    |
                    |  (Real browser    |
                    |   with your       |
                    |   logged-in       |
                    |   session)        |
                    +-------------------+

  Supporting files:
  - profile.json          Your personal data, work history, skills
  - config.json           Salary, search keywords, preferences
  - session_tracker.py    Persists state across sessions
  - dedup.py              Cross-platform duplicate detection
  - applications_log.json Record of all submitted applications
```

## Quick Start

```bash
# 1. Clone the repository
git clone https://github.com/YOUR_USERNAME/job-application-agent.git
cd job-application-agent

# 2. Run setup
bash init.sh

# 3. Edit profile.json with your information
#    (name, email, work history, skills, etc.)

# 4. Copy your resume PDF to resumes/
#    Update the paths in profile.json

# 5. Edit config.json
#    (salary, search keywords, locations)

# 6. Open Chrome, log in to LinkedIn

# 7. Start Claude Code
claude

# 8. Tell Claude:
#    "Read JOB_APPLY_GUIDE.md and apply to 10 remote jobs on LinkedIn"
```

See [SETUP_GUIDE.md](SETUP_GUIDE.md) for detailed instructions.

## Requirements

- **macOS** (required -- uses AppleScript to control Chrome)
- **Google Chrome**
- **Python 3.6+** (no pip dependencies)
- **Claude Code CLI** (https://docs.anthropic.com/claude-code)

## How It Works

1. **You start Claude Code** in this directory and give it a task (e.g., "apply to 10 remote jobs on LinkedIn").

2. **Claude reads `JOB_APPLY_GUIDE.md`** to understand the full workflow, your profile, and ATS-specific playbooks.

3. **Claude controls Chrome** by calling `job_agent.py` commands via the terminal:
   - `navigate` to job pages
   - `extract_page` to read form fields (this is Claude's "eyes")
   - `type_field`, `select_option`, `upload_file` to fill forms
   - `click_text` to submit

4. **The agent uses AppleScript + JavaScript injection** to interact with your real Chrome browser. This means your logged-in sessions, cookies, and extensions are all preserved. No separate browser instance, no Selenium, no Playwright.

5. **Results are logged** to `applications_log.json` and `session_state.json` for tracking and deduplication.

## Supported ATS Platforms

| Platform | Detection | Complexity |
|----------|-----------|------------|
| **Greenhouse** | `boards.greenhouse.io` | Single page |
| **Ashby** | `jobs.ashbyhq.com` | Single page (React) |
| **Lever** | `jobs.lever.co` | Single page (simplest) |
| **Workday** | `myworkdayjobs.com` | Multi-step wizard (most complex) |
| **SmartRecruiters** | `smartrecruiters.com` | 2-3 steps |
| **Workable** | `workable.com` | Single page |
| **iCIMS** | `icims.com` | Multi-step (iframe-based) |
| **Phenom** | `phenom.com` | Multi-step (React) |
| **JazzHR** | `applytojob.com` | Single page |
| **Jobvite** | `jobvite.com` | Standard forms |
| **BambooHR** | `bamboohr.com` | Single page |
| **Taleo** | `taleo.net` | Multi-step (legacy) |
| **LinkedIn Easy Apply** | `linkedin.com/jobs` | Dialog-based |

The agent auto-detects the ATS platform via URL patterns and page source analysis, then follows the appropriate playbook.

## File Structure

```
job-agent-public/
  job_agent.py            Main CLI -- all browser commands
  chrome_helpers.py       Low-level Chrome control (AppleScript + JS)
  session_tracker.py      Session state persistence
  dedup.py                Cross-platform duplicate detection
  profile_template.json   Template -- copy to profile.json and fill in
  config.json             Settings (salary, keywords, preferences)
  init.sh                 Setup script
  JOB_APPLY_GUIDE.md      Complete guide for Claude (read at session start)
  SETUP_GUIDE.md           Human setup instructions
  SKILL.md                Claude Code skill definition
  README.md               This file
  .gitignore              Excludes personal data from git
  resumes/                Your resume PDFs (gitignored)
  screenshots/            Auto-captured screenshots (gitignored)
```

Auto-generated at runtime (gitignored):
```
  profile.json            Your personal data (from template)
  applications_log.json   Record of all submitted applications
  session_state.json      Current session state
  job_queue.json          Saved job queue
  application_responses.json  Saved form Q&A per application
```

## Limitations

- **macOS only** -- relies on AppleScript for Chrome control. Will not work on Windows or Linux.
- **Google Chrome only** -- does not support Firefox, Safari, or other browsers.
- **Requires Chrome accessibility permissions** -- macOS will prompt you to grant terminal accessibility access.
- **Cannot solve CAPTCHAs** -- if a CAPTCHA appears, you must solve it manually.
- **LinkedIn rate limits** -- LinkedIn limits Easy Apply to ~35 applications per day. The agent handles this by switching to external portals.
- **Same-origin iframe restriction** -- can only interact with iframes from the same domain. Cross-origin iframes (rare in ATS) are not supported.
- **No headless mode** -- Chrome must be visible on screen. The agent needs to interact with the active tab.
- **One application at a time** -- cannot run multiple instances simultaneously.

## License

MIT License

Copyright (c) 2025

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
