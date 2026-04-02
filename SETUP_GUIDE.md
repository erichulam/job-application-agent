# Setup Guide

Step-by-step instructions to get the Job Application Agent running on your machine.

---

## Requirements

- **macOS** (required -- uses AppleScript to control Chrome)
- **Google Chrome** (must be installed at `/Applications/Google Chrome.app`)
- **Python 3.6+** (check with `python3 --version`)
- **Claude Code CLI** (install from https://docs.anthropic.com/claude-code)
- No pip dependencies needed -- the agent uses only Python standard library

---

## Quick Start

```bash
# 1. Clone or download the repository
git clone https://github.com/YOUR_USERNAME/job-agent-public.git
cd job-agent-public

# 2. Run the setup script
bash init.sh

# 3. Fill in your profile
#    Edit profile.json with your personal info, work history, skills, etc.

# 4. Add your resume
#    Copy your resume PDF(s) to the resumes/ directory
#    Update the paths in profile.json -> resumes and resume_routing sections

# 5. Configure settings
#    Edit config.json: salary, search keywords, locations, etc.

# 6. Open Chrome, log in to LinkedIn and/or Indeed

# 7. Start Claude Code in this directory and tell it:
#    "Read JOB_APPLY_GUIDE.md and apply to jobs on LinkedIn"
```

---

## How to Fill profile_template.json

The setup script copies `profile_template.json` to `profile.json`. Open `profile.json` and replace all placeholder values:

### Personal Information
```json
"personal": {
    "first_name": "Jane",
    "last_name": "Smith",
    "email": "jane.smith@gmail.com",
    "phone": "555-123-4567",
    "location": "San Francisco, CA",
    "city": "San Francisco",
    "state": "CA",
    "zip_code": "94105",
    "linkedin_url": "https://www.linkedin.com/in/janesmith/",
    "portfolio_url": "https://janesmith.dev",
    "website": ""
}
```

### Professional Summary
```json
"professional": {
    "current_title": "Senior Software Engineer",
    "years_experience": "6",
    "summary": "Senior Software Engineer with 6+ years building scalable backend systems...",
    "desired_roles": ["Senior Software Engineer", "Staff Engineer", "Backend Engineer"],
    "remote_preference": "Remote",
    "start_date": "Immediately"
}
```

### Work History
Add all relevant positions. Include metrics where possible:
```json
"work_history": [
    {
        "company": "Stripe",
        "title": "Senior Software Engineer",
        "start_date": "Mar 2021",
        "end_date": "Present",
        "current": true,
        "description": "Led payments infrastructure team. Reduced API latency by 40%..."
    }
]
```

### Resume Routing
If you have multiple resume versions (e.g., one for senior roles, one for mid-level):
```json
"resume_routing": {
    "standard": {
        "file": "resumes/Jane_Smith_Resume.pdf",
        "use_when": "Mid-level roles, general applications",
        "email": "jane.smith@gmail.com"
    },
    "senior": {
        "file": "resumes/Jane_Smith_Resume_Senior.pdf",
        "use_when": "Senior, staff, principal, director roles",
        "email": "jane.smith@gmail.com"
    }
}
```

If you only have one resume, use the same file for both.

### Legal / EEO
Fill in honestly. These are used for EEO (Equal Employment Opportunity) forms:
```json
"legal": {
    "work_authorization": "Authorized to work in the US",
    "sponsorship_needed": "No",
    "veteran_status": "No",
    "disability_status": "No",
    "gender": "Female",
    "race_ethnicity": "White"
}
```

---

## How to Configure config.json

### Salary Settings
Set your minimum acceptable salary and target ranges:
```json
"salary_minimum": {
    "annual": 150000,
    "hourly": 75
},
"salary_targets": {
    "annual_standard": 160000,
    "annual_senior": 190000,
    "annual_director": 220000,
    "hourly_standard": 80,
    "hourly_senior": 100
}
```

### Search Keywords
List the job titles you want to search for:
```json
"search_keywords": [
    "Senior Software Engineer",
    "Staff Software Engineer",
    "Backend Engineer",
    "Platform Engineer"
]
```

### Do Not Apply
Companies you want to skip (e.g., current employer, known bad actors):
```json
"do_not_apply_companies": ["CurrentEmployer", "BadCompany"]
```

### Work Type Preference
Order determines priority:
```json
"work_type_preference": ["remote", "hybrid", "onsite"]
```

---

## How to Use with Claude Code

The key workflow is:

1. **Open Chrome** and log in to LinkedIn (and/or Indeed).

2. **Start Claude Code** in the project directory:
   ```bash
   cd job-agent-public
   claude
   ```

3. **Give Claude a task**. Examples:

   - **Full auto session**:
     > "Read JOB_APPLY_GUIDE.md and apply to 10 Senior Software Engineer remote jobs on LinkedIn"

   - **Single application**:
     > "Read JOB_APPLY_GUIDE.md. I have a Greenhouse application open in Chrome. Fill it out and submit."

   - **Resume from where you left off**:
     > "Read JOB_APPLY_GUIDE.md. Check session_tracker status and continue applying."

   - **External ATS only**:
     > "Read JOB_APPLY_GUIDE.md. Process the saved job queue -- apply to external portal jobs."

4. **Claude reads the guide**, extracts page content from Chrome, fills forms, and submits applications.

5. **Watch Chrome** -- Claude controls it in real-time. You'll see pages loading, forms filling, buttons clicking.

6. **Intervene if needed** -- if a CAPTCHA appears or something goes wrong, tell Claude to pause and handle it manually.

---

## ATS Platform Playbooks

The agent handles these ATS (Applicant Tracking System) platforms. See `JOB_APPLY_GUIDE.md` Section 6 for full playbooks.

| ATS | Detect Pattern | Complexity |
|-----|---------------|------------|
| Greenhouse | `boards.greenhouse.io` | Simple (single page) |
| Ashby | `jobs.ashbyhq.com` | Simple (single page, React) |
| Lever | `jobs.lever.co` | Simplest (single page) |
| Workday | `myworkdayjobs.com` | Complex (multi-step wizard) |
| SmartRecruiters | `smartrecruiters.com` | Medium (2-3 steps) |
| Workable | `workable.com` | Simple (single page) |
| iCIMS | `icims.com` | Complex (multi-step, iframe) |
| Phenom | `phenom.com` | Complex (multi-step, React) |
| JazzHR | `applytojob.com` | Simple |
| Jobvite | `jobvite.com` | Medium |
| BambooHR | `bamboohr.com` | Simple |
| Taleo | `taleo.net` | Complex (legacy) |
| LinkedIn Easy Apply | `linkedin.com/jobs` | Medium (dialog-based) |

---

## CLI Command Reference

All commands are run via:
```bash
python3 job_agent.py <command> [args]
```

### Navigation
```bash
python3 job_agent.py navigate "https://example.com/apply"
python3 job_agent.py get_url
python3 job_agent.py get_page_text
python3 job_agent.py wait_for_load --timeout 15
python3 job_agent.py screenshot --name "step1"
python3 job_agent.py detect_ats
python3 job_agent.py extract_page
```

### Form Filling
```bash
python3 job_agent.py type_field "#firstName" "Jane"
python3 job_agent.py clear_field "#firstName"
python3 job_agent.py select_option "#country" "United States"
python3 job_agent.py radio_select "gender" "Female"
python3 job_agent.py checkbox "#agree" check
python3 job_agent.py get_field_value "#salary"
python3 job_agent.py upload_file "input[type=file]" "resumes/resume.pdf"
```

### Clicking & Scrolling
```bash
python3 job_agent.py click_text "Submit Application"
python3 job_agent.py click_selector "#submitBtn"
python3 job_agent.py scroll down 800
python3 job_agent.py scroll_to "#eeo-section"
```

### LinkedIn Easy Apply
```bash
python3 job_agent.py linkedin_extract_dialog
python3 job_agent.py linkedin_type_combobox "[aria-label='City']" "San Francisco"
python3 job_agent.py linkedin_click_radio "Yes"
python3 job_agent.py linkedin_dismiss_save discard
```

### Job Queue
```bash
python3 job_agent.py queue add "https://..." --company "Stripe" --role "SWE"
python3 job_agent.py queue list
python3 job_agent.py queue next
python3 job_agent.py queue update "job_123" "completed"
```

### Application Log
```bash
python3 job_agent.py log add "job_123" submitted --company "Stripe" --title "SWE"
python3 job_agent.py log list --last 10
python3 job_agent.py log stats
python3 job_agent.py log check "Stripe"
```

### Session Tracker
```bash
python3 session_tracker.py status
python3 session_tracker.py summary
python3 session_tracker.py start linkedin
python3 session_tracker.py applied "Stripe" "Senior SWE" "job_123"
python3 session_tracker.py searched "software engineer" "remote"
python3 session_tracker.py error "CAPTCHA detected"
python3 session_tracker.py clear_error
python3 session_tracker.py rate_limited
python3 session_tracker.py clear_rate_limit
```

### Screen Management
```bash
python3 job_agent.py wake_screen
python3 job_agent.py keep_awake --duration 3600
```

---

## Troubleshooting

### "AppleScript error: Application isn't running"
Chrome is not open. Launch Chrome first.

### "Element not found" errors
The page may not have finished loading. Try:
```bash
python3 job_agent.py wait_for_load --timeout 30
python3 job_agent.py extract_page  # Re-read the page
```

### Form values don't stick (React/Angular sites)
The `type_field` command already tries two strategies (native setter + execCommand). If both fail, try:
1. `clear_field` first, then `type_field`
2. Click the field first: `click_selector`, then `type_field`

### LinkedIn Easy Apply dialog not found
Check if the dialog is actually open in Chrome. The dialog detection checks both regular DOM and shadow DOM.

### iCIMS forms not working
Every command must include `--iframe icims_content_iframe`. This is the most common iCIMS mistake.

### Screen goes to sleep mid-session
Always run `keep_awake --duration 3600` at the start of every session.

### Rate limited on LinkedIn
This is normal after ~35 applications/day. The agent should automatically switch to external portal applications. Rate limits reset daily.

### CAPTCHA appears
Tell Claude to pause. Solve the CAPTCHA manually in Chrome, then tell Claude to continue.

### "File not found" on resume upload
Check that:
1. The resume file exists in the `resumes/` directory
2. The path in `profile.json` matches the actual filename
3. Use absolute paths if relative paths don't work

### Chrome accessibility permissions
macOS may ask for accessibility permissions the first time. Go to System Settings -> Privacy & Security -> Accessibility, and enable your terminal app (Terminal.app, iTerm2, etc.).
