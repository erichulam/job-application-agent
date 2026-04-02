#!/bin/bash
# Job Application Agent — Initial Setup Script
# Run this once after cloning the repository.

set -e

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$SCRIPT_DIR"

echo "============================================"
echo "  Job Application Agent — Setup"
echo "============================================"
echo ""

# 1. Create profile.json from template if it doesn't exist
if [ ! -f "profile.json" ]; then
    cp profile_template.json profile.json
    echo "[OK] Created profile.json from template."
    echo "     -> IMPORTANT: Edit profile.json with your personal information."
else
    echo "[SKIP] profile.json already exists."
fi

# 2. Create directories
mkdir -p screenshots
echo "[OK] Created screenshots/ directory."

mkdir -p resumes
echo "[OK] Created resumes/ directory."

# 3. Check Python 3
if command -v python3 &> /dev/null; then
    PY_VERSION=$(python3 --version 2>&1)
    echo "[OK] $PY_VERSION found."
else
    echo "[WARN] Python 3 not found. Install it: brew install python3"
fi

# 4. Check Chrome
if [ -d "/Applications/Google Chrome.app" ]; then
    echo "[OK] Google Chrome found."
else
    echo "[WARN] Google Chrome not found at /Applications/Google Chrome.app"
    echo "       Install Chrome from https://www.google.com/chrome/"
fi

echo ""
echo "============================================"
echo "  Next Steps:"
echo "============================================"
echo ""
echo "  1. Edit profile.json with your personal information"
echo "     (name, email, phone, work history, skills, etc.)"
echo ""
echo "  2. Copy your resume PDF(s) to the resumes/ directory"
echo "     Update the 'resumes' and 'resume_routing' sections"
echo "     in profile.json with the correct file paths."
echo ""
echo "  3. Edit config.json to customize:"
echo "     - salary_minimum and salary_targets"
echo "     - search_keywords (job titles to search)"
echo "     - search_locations"
echo "     - do_not_apply_companies"
echo "     - max_apps_per_session"
echo ""
echo "  4. Open Google Chrome and log in to LinkedIn / Indeed"
echo ""
echo "  5. Start Claude Code and tell it:"
echo "     'Read JOB_APPLY_GUIDE.md and apply to jobs on LinkedIn'"
echo ""
echo "============================================"
echo "  Setup complete!"
echo "============================================"
