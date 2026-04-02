# Job Application Guide

> **Before using this guide:** Fill in `profile_template.json` and save it as `profile.json`. Review `config.json` and adjust settings to match your preferences. All `{{PROFILE.*}}` references below refer to fields in your `profile.json`.

One file to read at the start of every job application session. Tells Claude everything needed to apply to jobs.

---

## 1. Applicant Profile

**{{PROFILE.personal.first_name}} {{PROFILE.personal.last_name}}** | {{PROFILE.professional.current_title}} | {{PROFILE.professional.years_experience}}+ years experience
- Phone: {{PROFILE.personal.phone}} | Location: {{PROFILE.personal.location}}
- LinkedIn: {{PROFILE.personal.linkedin_url}}
- Full profile data: `profile.json`

**Work History** (use these -- never fabricate companies):
- Read from `profile.json` -> `work_history` array. Each entry has company, title, start_date, end_date, description.

**Education**: Read from `profile.json` -> `education` array.
**Certifications**: Read from `profile.json` -> `certifications` array.

---

## 2. Resume Routing Rules

### LinkedIn -- ALWAYS senior resume
- Resume: `{{PROFILE.resume_routing.senior.file}}`
- Email: `{{PROFILE.resume_routing.senior.email}}`
- No exceptions. Every LinkedIn application (Easy Apply or external) uses the senior resume.

### Indeed / External ATS -- route by role level

| Role Level | Resume | Email |
|-----------|--------|-------|
| Mid-level, junior, contract, staffing agency | `{{PROFILE.resume_routing.standard.file}}` (standard) | `{{PROFILE.resume_routing.standard.email}}` |
| Senior, Principal, Director+, VP, startup, AI/ML, FAANG/growth-stage | `{{PROFILE.resume_routing.senior.file}}` (senior) | `{{PROFILE.resume_routing.senior.email}}` |

Standard resume is the toned-down version for roles where full experience might seem overqualified.

---

## 3. Form Answer Rules

### EEO / Demographics
| Question | Answer |
|----------|--------|
| Gender | {{PROFILE.legal.gender}} |
| Race/Ethnicity | {{PROFILE.legal.race_ethnicity}} |
| Disability | {{PROFILE.legal.disability_status}} |
| Veteran | {{PROFILE.legal.veteran_status}} |

### Screening Questions
| Question | Answer |
|----------|--------|
| Work authorization | {{PROFILE.legal.work_authorization}} |
| Sponsorship needed | {{PROFILE.legal.sponsorship_needed}} |
| Willing to travel | {{PROFILE.screening_answers.willing_to_travel}} |
| Background check | {{PROFILE.screening_answers.background_check_consent}} |
| Drug test consent | {{PROFILE.screening_answers.drug_test_consent}} |
| Non-compete | {{PROFILE.screening_answers.non_compete}} |
| Start date | {{PROFILE.professional.start_date}} |
| Remote preference | {{PROFILE.professional.remote_preference}} |
| Salary expectation (annual) | Never below {{CONFIG.salary_minimum.annual}}. Use {{CONFIG.salary_targets.annual_standard}} for standard roles, {{CONFIG.salary_targets.annual_senior}} for senior roles. Match to posted range if higher. |
| Hourly rate | Never below {{CONFIG.salary_minimum.hourly}}/hr. Use {{CONFIG.salary_targets.hourly_standard}}-{{CONFIG.salary_targets.hourly_senior}}/hr for senior contract roles. |

---

## 3b. Application Prioritization

When searching and applying, process jobs in this priority order (configured in `config.json`):

1. **Remote + AI** -- Remote roles with AI/ML focus (highest priority)
2. **Remote** -- Remote roles without AI focus
3. **Hybrid + AI** -- Hybrid roles with AI/ML focus
4. **Hybrid** -- Hybrid roles without AI focus (lowest priority)

Within each tier, prefer higher-paying and more senior roles. Skip onsite non-AI roles entirely unless explicitly told otherwise.

---

## 4. How to Apply -- Workflow

### Step 0: Setup
```bash
# Check session state (apps today, rate limits, etc.)
python3 job-agent-public/session_tracker.py summary

# Start session
python3 job-agent-public/session_tracker.py start linkedin

# Keep screen awake
python3 job-agent-public/job_agent.py keep_awake --duration 3600
```

### Step 1: Navigate to job & CHECK FOR DUPLICATES
```bash
python3 job-agent-public/job_agent.py navigate "https://..."

# MANDATORY: Check BEFORE applying -- by company name AND job ID
python3 job-agent-public/job_agent.py log check "<company_name>"
python3 job-agent-public/job_agent.py log check "<job_id>"
```
If `"applied": true`, **SKIP this job**. Check by company name to catch cross-platform duplicates (e.g., applied on LinkedIn, now seeing same company on Indeed).

```bash
python3 job-agent-public/job_agent.py detect_ats
```

### Step 2: Extract page & fill forms
```bash
# Get all form fields, buttons, headings as JSON
python3 job-agent-public/job_agent.py extract_page

# Fill fields
python3 job-agent-public/job_agent.py type_field "<selector>" "<value>"
python3 job-agent-public/job_agent.py select_option "<selector>" "<value>"
python3 job-agent-public/job_agent.py radio_select "<name>" "<value>"
python3 job-agent-public/job_agent.py checkbox "<selector>" check
python3 job-agent-public/job_agent.py upload_file "<selector>" "<resume_path>"

# Click buttons
python3 job-agent-public/job_agent.py click_text "Submit"
python3 job-agent-public/job_agent.py click_selector "<selector>"
```

### Step 3: LinkedIn Easy Apply (special commands)
```bash
python3 job-agent-public/job_agent.py linkedin_extract_dialog
python3 job-agent-public/job_agent.py linkedin_type_combobox "<selector>" "<text>"
python3 job-agent-public/job_agent.py linkedin_click_radio "<label_text>"
python3 job-agent-public/job_agent.py linkedin_dismiss_save discard
```

### Step 4: Log result
```bash
python3 job-agent-public/session_tracker.py applied "Company" "Title" "job_id"
python3 job-agent-public/job_agent.py log add "<job_id>" submitted --company "Company" --title "Title" --url "<url>" --notes "..."
```

### Step 5: Easy Apply Limit Fallback

When LinkedIn shows "limit daily submissions" (typically after ~35 apps/day):

1. Record the rate limit:
   ```bash
   python3 job-agent-public/session_tracker.py rate_limited
   ```
2. **Switch to external portal applications**. Pull from the saved queue:
   ```bash
   python3 job-agent-public/job_agent.py queue list
   ```
   Or check `saved_jobs_queue.json` for pending external-apply jobs.
3. For each job: navigate to the company careers page -> `detect_ats` -> follow the matching **ATS playbook in Section 6** below.
4. Resume routing: jobs sourced from LinkedIn always use senior resume + senior email.
5. Log with: `--notes "External portal apply (Easy Apply limit). ATS: <ats_type>"`
6. **Next session**: Rate limits reset daily. Try Easy Apply first; if limited again immediately, go straight to external portals.

---

## 5. Job Agent CLI Quick Reference

All commands output JSON. Run from the project directory.

**Navigation**: `navigate <url>` | `get_url` | `get_page_text` | `wait_for_load` | `screenshot [--name]` | `detect_ats` | `extract_page`

**Form filling**: `type_field <sel> <val>` | `clear_field <sel>` | `select_option <sel> <val>` | `radio_select <name> <val>` | `checkbox <sel> check|uncheck` | `get_field_value <sel>` | `upload_file <sel> <path>`

**Clicking**: `click_selector <sel>` | `click_text <text>` | `scroll up|down [px]` | `scroll_to <sel>`

**LinkedIn**: `linkedin_extract_dialog` | `linkedin_type_combobox <sel> <text>` | `linkedin_click_radio <label>` | `linkedin_dismiss_save save|discard`

**Queue**: `queue add <url> [--company --role --priority]` | `queue list` | `queue next` | `queue update <id> <status>` | `queue remove <id>`

**Log**: `log add <id> <status> [--company --title --url --notes]` | `log list [--last N]` | `log stats` | `log check <query>`

**Screen**: `wake_screen` | `keep_awake [--duration 1800]`

**ATS-specific**: `workday_dropdown <sel> <val>`

All form commands support `--iframe <id>` for iframe-embedded forms (iCIMS, etc.).

---

## 6. ATS Platform Playbooks

Run `detect_ats` after landing on any application page. Match the result to a playbook below and follow it.

### 6.1 Greenhouse

**Detect**: URL contains `boards.greenhouse.io` or `greenhouse.io`.
**Flow**: Single long-form page. All fields visible, scroll down, submit at bottom.

**Steps**:
1. `extract_page` -- standard HTML `<input>`, `<select>`, `<textarea>`.
2. `type_field` for First Name, Last Name, Email, Phone, LinkedIn URL.
3. `upload_file` on `input[type=file]` for resume.
4. `select_option` for dropdowns, `radio_select` for Yes/No, `type_field` for text/number.
5. EEO: standard select dropdowns -- use Section 3 answers.
6. `click_text "Submit Application"`.
7. Confirm: look for "Application submitted" or "Thank you" in `get_page_text`.

**Gotchas**:
- Some dropdowns are custom divs, not `<select>`. If `select_option` fails, `click_text` the trigger then `click_text` the option.
- Some boards use iframe `greenhouse_job_board` -- `extract_page` auto-detects this.
- Resume upload may show drag-and-drop zone instead of file input. Click the zone to trigger dialog.

---

### 6.2 Ashby

**Detect**: URL contains `jobs.ashbyhq.com`.
**Flow**: Single-page form. React-based. Submit at bottom.

**Steps**:
1. `extract_page` -- fields have good `aria-label` and `id` attributes.
2. `type_field` for all text fields (native setter trick fires automatically for React).
3. `upload_file` for resume -- DataTransfer API works reliably.
4. `select_option` for dropdowns, `type_field` for text, `radio_select` for Yes/No.
5. `click_text "Submit"` or `click_text "Submit application"`.
6. Confirm: "Your application has been submitted".

**Gotchas**:
- React-based -- plain `.value =` won't work, but `type_field` handles this automatically.
- Location field may be a typeahead. If autocomplete doesn't trigger, type a few chars, wait 1s, then `click_text` on the dropdown suggestion.
- Form structure is identical across all Ashby companies -- good for rapid batch applications.

---

### 6.3 Lever

**Detect**: URL contains `jobs.lever.co` or `lever.co`.
**Flow**: Single-page form. Simplest external ATS. Fewest custom questions.

**Steps**:
1. If on job description page (no form visible), `click_text "Apply for this job"` first.
2. `extract_page` -- standard form fields.
3. `type_field` for name fields. Note: sometimes a single "Full Name" field instead of separate first/last.
4. `upload_file` for resume.
5. Fill any additional questions (usually 0-3).
6. `click_text "Submit application"`.
7. Confirm: "Application submitted" or "Thanks for applying".

**Gotchas**:
- Apply form may be below the fold. `scroll down 1000` if `extract_page` shows no form fields.
- Fastest ATS to complete -- usually just personal info + resume.

---

### 6.4 Workday

**Detect**: URL contains `myworkdayjobs.com`, `myworkday.com`, `wd1.`, `wd3.`, `wd5.`.
**Flow**: Multi-step wizard (3-7 steps). Custom web components. **Most complex ATS.**

**Steps**:
1. Click "Apply" button. May need "Apply Manually" or "Create an account" if sign-in page appears.
2. For EACH wizard step:
   a. `extract_page` to read current step fields.
   b. `type_field` for text inputs (look for `[data-automation-id]` selectors).
   c. **`workday_dropdown "<selector>" "<value>"`** for dropdowns -- Workday does NOT use `<select>`.
   d. `upload_file` for resume (usually first step).
   e. `click_text "Next"` or `click_text "Continue"`.
3. Final step: `click_text "Submit"`.
4. Confirm: "Application Submitted" or "Thank you".

**Gotchas**:
- **NEVER use `select_option` on Workday** -- dropdowns are custom web components. Always use `workday_dropdown`.
- `[data-automation-id]` attributes are the most reliable selectors (e.g., `[data-automation-id="legalNameSection_firstName"]`).
- If asked for full work history entry, prefer "Continue Without" or "Skip" -- the uploaded resume has the info.
- Pages can be slow. Use `wait_for_load` between steps.

---

### 6.5 SmartRecruiters

**Detect**: URL contains `smartrecruiters.com`.
**Flow**: 2-3 step wizard. Standard-ish HTML forms.

**Steps**:
1. `click_text "Apply Now"` if on job description page.
2. `extract_page` per step.
3. `type_field` for personal info, `upload_file` for resume.
4. `click_text "Next"` between steps, `click_text "Apply"` or `click_text "Submit"` on final.
5. Confirm submission.

**Gotchas**:
- May open application in a new tab -- check `get_url` to confirm.
- Some forms auto-parse the uploaded resume and pre-fill fields. Wait 2-3s after upload, then `extract_page` again before filling.

---

### 6.6 Workable

**Detect**: URL contains `workable.com` or `apply.workable.com`.
**Flow**: Single-page or 2-step. Standard HTML forms. Simple.

**Steps**:
1. `extract_page` -- standard fields.
2. Fill personal info, upload resume, answer questions.
3. `click_text "Submit"` or `click_text "Apply"`.

**Gotchas**:
- Some forms have a "Headline" field -- use {{PROFILE.professional.current_title}}.
- Similar simplicity to Lever.

---

### 6.7 iCIMS

**Detect**: URL contains `icims.com`.
**Flow**: Multi-step wizard (5+ steps). **ALL forms inside iframe.**

**Steps**:
1. `extract_page` -- auto-detects `icims_content_iframe` and extracts from inside it.
2. For EACH step, **every command needs `--iframe icims_content_iframe`**:
   ```bash
   python3 job-agent-public/job_agent.py type_field "<sel>" "<val>" --iframe icims_content_iframe
   python3 job-agent-public/job_agent.py select_option "<sel>" "<val>" --iframe icims_content_iframe
   python3 job-agent-public/job_agent.py upload_file "<sel>" "<path>" --iframe icims_content_iframe
   python3 job-agent-public/job_agent.py click_text "Next" --iframe icims_content_iframe
   ```
3. Submit on final step (inside iframe).

**Gotchas**:
- **Forgetting `--iframe` is the #1 iCIMS failure.** Form elements only exist inside the iframe.
- Buttons are often `<a>` tags with class `iCIMS_PrimaryButton`, not `<button>`. `click_text` handles these.
- Can have 5-7 steps. Track progress via step indicators.

---

### 6.8 Phenom

**Detect**: URL contains `phenom.com`, `phenompeople.com`, or `/us/en/apply`, `/us/en/job/`. Also company-specific career domains.
**Flow**: Multi-step wizard (5-7 steps). Custom React components.

**Steps**:
1. `extract_page` per step.
2. `type_field` -- may use `execCommand('insertText')` fallback for Phenom's React components (auto-detected).
3. `upload_file` for resume -- **may trigger native browser alert** (auto-dismissed).
4. `click_text "Next"` or `click_text "Continue"` between steps.
5. Submit on final step.

**Gotchas**:
- If `detect_ats` returns "unknown" but URL has `/us/en/apply`, treat as Phenom.
- Native alerts after file upload are handled automatically by `upload_file`.
- Can have 7 steps -- be patient.

---

### 6.9 Other ATS (JazzHR, Jobvite, BambooHR, Taleo)

These are rare. Use the generic workflow (Section 4 Steps 1-4):
- **JazzHR** (`applytojob.com`, `jazz.co`): Standard HTML, single-page. No special handling.
- **Jobvite** (`jobvite.com`): Standard forms. May require account creation.
- **BambooHR** (`bamboohr.com`): Simple single-page forms.
- **Taleo** (`taleo.net`): Legacy Oracle ATS. Slow, multi-step, complex IDs. Use `extract_page` selectors carefully.

For any unknown ATS: `detect_ats` -> `extract_page` -> use generic fill workflow. Log the ATS type in notes for future reference.

---

## 7. Session State

```bash
python3 job-agent-public/session_tracker.py status    # Full JSON state
python3 job-agent-public/session_tracker.py summary   # One-line summary
python3 job-agent-public/session_tracker.py error "msg"  # Record error
python3 job-agent-public/session_tracker.py rate_limited  # Flag rate limit
```

Tracks: apps today, apps this week, total apps, keywords searched, companies applied, rate limit status, last error.

---

## 8. Key Files

| File | What |
|------|------|
| `profile.json` | Full profile, work history, resume paths, EEO |
| `config.json` | Salary settings, search keywords, priorities, do-not-apply list |
| `job_agent.py` | Browser automation CLI (this guide's commands) |
| `chrome_helpers.py` | Chrome control via AppleScript+JS |
| `session_tracker.py` | Session state persistence |
| `dedup.py` | Cross-platform deduplication |
| `session_state.json` | Current session state (auto-generated) |
| `applications_log.json` | All submitted applications (auto-generated) |
| `job_queue.json` | Active job queue (auto-generated) |
| `resumes/` | Resume PDF files |

---

## 9. Gotchas

- **Skip already-applied jobs**: Before applying, run `log check "<company>"` to check by company name, job ID, or URL. Skip if `"applied": true`. Also check LinkedIn IDs from URL `/jobs/view/<ID>/` against the log. Always log with `--company` and `--title` flags for reliable future matching.
- **Never fabricate companies** in text answers -- use only the companies from your work history in profile.json.
- **Radio buttons**: Click the label, not the input -- `radio_select` handles this.
- **LinkedIn combobox** (city/school): Must use `linkedin_type_combobox` (char-by-char typing).
- **Screen sleep kills automation**: Always run `keep_awake` at start.
- **Rate limits**: If LinkedIn rate-limits, follow Step 5 (Easy Apply Limit Fallback) -- switch to external portal applications instead of stopping.
- **IC roles only** (if configured): Only apply to Individual Contributor (IC) roles. Skip any people manager positions (e.g., "Engineering Manager", "Director of Engineering managing a team of X"). Check `config.json` -> `role_filter.ic_only`.
- **DONOTAPPLY companies**: Never apply to companies listed in `config.json` -> `do_not_apply_companies`. Skip on all platforms.
