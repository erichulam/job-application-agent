#!/usr/bin/env python3
"""
Job Application Agent — Browser interaction toolkit for Claude Code.

All output is JSON to stdout (machine-readable). Status messages go to stderr.
Claude Code calls these commands via Bash, reads the JSON, decides next action.

Usage:
  python3 job_agent.py navigate <url>
  python3 job_agent.py extract_page
  python3 job_agent.py screenshot [--name NAME]
  python3 job_agent.py detect_ats
  python3 job_agent.py get_url
  python3 job_agent.py get_page_text
  python3 job_agent.py wait_for_load [--timeout 15]

  python3 job_agent.py type_field <selector> <value>
  python3 job_agent.py clear_field <selector>
  python3 job_agent.py click_selector <selector>
  python3 job_agent.py click_text <text>
  python3 job_agent.py select_option <selector> <value>
  python3 job_agent.py scroll <up|down> [amount]
  python3 job_agent.py scroll_to <selector>
  python3 job_agent.py radio_select <name> <value>
  python3 job_agent.py checkbox <selector> <check|uncheck>
  python3 job_agent.py get_field_value <selector>
  python3 job_agent.py upload_file <selector> <file_path>

  python3 job_agent.py linkedin_extract_dialog
  python3 job_agent.py linkedin_type_combobox <selector> <text>
  python3 job_agent.py linkedin_click_radio <label_text>
  python3 job_agent.py linkedin_dismiss_save <save|discard>
  python3 job_agent.py wake_screen
  python3 job_agent.py keep_awake [--duration 1800]

  python3 job_agent.py queue add <url> [--company NAME] [--role TITLE] [--priority N]
  python3 job_agent.py queue list
  python3 job_agent.py queue next
  python3 job_agent.py queue update <job_id> <status>
  python3 job_agent.py queue remove <job_id>
  python3 job_agent.py log add <job_id> <status> [--notes TEXT]
  python3 job_agent.py log list [--last N]
  python3 job_agent.py log stats
"""

import argparse
import base64
import json
import os
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

# Add parent directory so chrome_helpers can be imported
sys.path.insert(0, str(Path(__file__).resolve().parent))
from chrome_helpers import (
    chrome_activate, chrome_get_url, chrome_get_title, chrome_js,
    chrome_navigate, chrome_wait_for_load, human_delay, osascript,
    wait_for_selector, wait_for_text, _esc_js,
    keep_screen_awake, wake_screen,
    _find_linkedin_dialog, linkedin_dialog_exists, linkedin_dialog_js,
    linkedin_type_combobox, linkedin_click_radio_label,
)

# ── Paths ─────────────────────────────────────────────────────────────────────

BASE_DIR = Path(__file__).resolve().parent
SCREENSHOTS_DIR = BASE_DIR / "screenshots"
RESUMES_DIR = BASE_DIR / "resumes"
QUEUE_FILE = BASE_DIR / "job_queue.json"
LOG_FILE = BASE_DIR / "applications_log.json"
PROFILE_FILE = BASE_DIR / "profile.json"
RESPONSES_FILE = BASE_DIR / "application_responses.json"

SCREENSHOTS_DIR.mkdir(exist_ok=True)
RESUMES_DIR.mkdir(exist_ok=True)


def _out(data):
    """Print JSON to stdout."""
    print(json.dumps(data, indent=2))


def _err(msg):
    """Print status to stderr."""
    print(msg, file=sys.stderr)


def _get_iframe_doc_prefix(iframe_id):
    """Return JS prefix to get the iframe's document, or empty for top-level."""
    if not iframe_id:
        return ""
    return f"document.getElementById('{_esc_js(iframe_id)}').contentDocument."


def _iframe_query(selector, iframe_id=None):
    """Return JS expression to querySelector inside optional iframe."""
    es = _esc_js(selector)
    if iframe_id:
        ei = _esc_js(iframe_id)
        return f"document.getElementById('{ei}').contentDocument.querySelector('{es}')"
    return f"document.querySelector('{es}')"


def _iframe_js(js_code, iframe_id=None, timeout=10):
    """Execute JS, optionally inside an iframe. Returns raw result string.
    For iframe: injects a bridge function, then calls it."""
    if not iframe_id:
        return chrome_js(js_code, timeout=timeout)

    # Strategy: write the code as a string to a global, then eval it in iframe context
    # This avoids double-escaping issues
    ei = _esc_js(iframe_id)

    # Simple approach: just prefix querySelector calls with iframe doc access
    # For complex JS, we base64-encode and eval inside the iframe's window
    import base64
    encoded = base64.b64encode(js_code.encode()).decode()
    wrapper = (
        f"(function() {{"
        f"  var iframe = document.getElementById('{ei}');"
        f"  if (!iframe) return JSON.stringify({{success:false,error:'iframe not found'}});"
        f"  var win = iframe.contentWindow;"
        f"  var code = atob('{encoded}');"
        f"  return win.eval(code);"
        f"}})()"
    )
    return chrome_js(wrapper, timeout=timeout)


# ══════════════════════════════════════════════════════════════════════════════
# CORE COMMANDS
# ══════════════════════════════════════════════════════════════════════════════

def cmd_navigate(args):
    """Navigate Chrome to URL."""
    url = args.url
    _err(f"Navigating to {url}")
    chrome_navigate(url)
    time.sleep(1)
    chrome_wait_for_load(timeout=15)
    _out({"success": True, "url": chrome_get_url()})


def cmd_extract_page(args):
    """Extract simplified DOM as structured JSON — the key command for Claude Code.
    Automatically detects and extracts from same-origin iframes (e.g. iCIMS)."""
    js_code = r"""
    (function() {
        // Determine the target document — check for content iframes first
        var doc = document;
        var iframeId = '';
        var knownIframes = ['icims_content_iframe', 'greenhouse_job_board'];
        for (var fi = 0; fi < knownIframes.length; fi++) {
            var iframe = document.getElementById(knownIframes[fi]);
            if (iframe) {
                try {
                    var iDoc = iframe.contentDocument || iframe.contentWindow.document;
                    if (iDoc && iDoc.body && iDoc.body.innerText.length > 100) {
                        doc = iDoc;
                        iframeId = knownIframes[fi];
                        break;
                    }
                } catch(e) {}
            }
        }
        // Also check any large visible iframe
        if (!iframeId) {
            var iframes = document.querySelectorAll('iframe');
            for (var fi = 0; fi < iframes.length; fi++) {
                var f = iframes[fi];
                if (f.clientHeight > 200) {
                    try {
                        var iDoc = f.contentDocument || f.contentWindow.document;
                        if (iDoc && iDoc.body && iDoc.body.innerText.length > 200) {
                            doc = iDoc;
                            iframeId = f.id || f.name || ('iframe_' + fi);
                            break;
                        }
                    } catch(e) {}
                }
            }
        }

        var result = {
            url: location.href,
            title: document.title,
            iframe: iframeId || null,
            headings: [],
            forms: [],
            buttons: [],
            links: [],
            errors: [],
            progress: '',
            visible_text_summary: ''
        };

        // Headings for context
        doc.querySelectorAll('h1,h2,h3').forEach(function(h) {
            if (h.offsetParent !== null || h.clientHeight > 0) {
                result.headings.push({
                    tag: h.tagName.toLowerCase(),
                    text: h.innerText.trim().substring(0, 100)
                });
            }
        });

        // Helper: build a reliable CSS selector for an element
        function buildSelector(el) {
            if (el.id) return '#' + CSS.escape(el.id);
            if (el.getAttribute('data-automation-id'))
                return '[data-automation-id="' + el.getAttribute('data-automation-id') + '"]';
            if (el.name) {
                var byName = doc.querySelectorAll('[name="' + CSS.escape(el.name) + '"]');
                if (byName.length === 1) return '[name="' + el.name + '"]';
            }
            if (el.getAttribute('data-testid'))
                return '[data-testid="' + el.getAttribute('data-testid') + '"]';
            if (el.getAttribute('aria-label'))
                return '[aria-label="' + el.getAttribute('aria-label') + '"]';
            // Fallback: walk up to find an ancestor with id
            var path = [];
            var cur = el;
            for (var i = 0; i < 4 && cur && cur !== doc.body; i++) {
                var tag = cur.tagName.toLowerCase();
                if (cur.id) { path.unshift('#' + CSS.escape(cur.id)); break; }
                var parent = cur.parentElement;
                if (parent) {
                    var sibs = Array.from(parent.children).filter(function(c) { return c.tagName === cur.tagName; });
                    if (sibs.length > 1) tag += ':nth-of-type(' + (sibs.indexOf(cur) + 1) + ')';
                }
                path.unshift(tag);
                cur = parent;
            }
            return path.join(' > ');
        }

        // Helper: get the label for a form element
        function getLabel(el) {
            if (el.getAttribute('aria-label')) return el.getAttribute('aria-label');
            if (el.getAttribute('aria-labelledby')) {
                var lbl = doc.getElementById(el.getAttribute('aria-labelledby'));
                if (lbl) return lbl.innerText.trim();
            }
            if (el.id) {
                var forLbl = doc.querySelector('label[for="' + CSS.escape(el.id) + '"]');
                if (forLbl) return forLbl.innerText.trim();
            }
            var parentLbl = el.closest('label');
            if (parentLbl) {
                var clone = parentLbl.cloneNode(true);
                var inputs = clone.querySelectorAll('input,select,textarea');
                inputs.forEach(function(inp) { inp.remove(); });
                var txt = clone.innerText.trim();
                if (txt) return txt;
            }
            if (el.placeholder) return el.placeholder;
            if (el.name) return el.name;
            return '';
        }

        // Form fields
        var seenRadios = {};
        doc.querySelectorAll('input,textarea,select').forEach(function(el) {
            if (el.offsetParent === null && el.type !== 'hidden' && el.clientHeight === 0) return;
            if (el.type === 'hidden') return;

            var field = {
                tag: el.tagName.toLowerCase(),
                type: el.type || '',
                label: getLabel(el).substring(0, 150),
                selector: buildSelector(el),
                value: el.value || '',
                required: el.required || el.getAttribute('aria-required') === 'true'
            };

            if (el.name) field.name = el.name;
            if (el.placeholder) field.placeholder = el.placeholder;
            if (iframeId) field.iframe = iframeId;

            if (el.tagName === 'SELECT') {
                field.options = [];
                Array.from(el.options).forEach(function(opt) {
                    if (opt.value !== '') {
                        field.options.push({value: opt.value, text: opt.text.trim()});
                    }
                });
            }

            if (el.type === 'radio') {
                if (seenRadios[el.name]) return;
                seenRadios[el.name] = true;
                field.checked = el.checked;
                var radios = doc.querySelectorAll('input[name="' + CSS.escape(el.name) + '"]');
                field.group_options = [];
                radios.forEach(function(r) {
                    var rLabel = '';
                    var rParent = r.closest('label');
                    if (rParent) {
                        var c = rParent.cloneNode(true);
                        var inps = c.querySelectorAll('input');
                        inps.forEach(function(inp) { inp.remove(); });
                        rLabel = c.innerText.trim();
                    }
                    field.group_options.push({value: r.value, label: rLabel, checked: r.checked});
                });
            }

            if (el.type === 'checkbox') {
                field.checked = el.checked;
            }

            result.forms.push(field);
        });

        // Buttons (including links styled as buttons — common in ATS)
        doc.querySelectorAll('button, input[type="submit"], a[role="button"], [role="button"], a.iCIMS_PrimaryButton, a.iCIMS_SecondaryButton, .btn, a[class*="Button"], a[class*="button"], a[href*="apply"]').forEach(function(el) {
            if (el.offsetParent === null && el.clientHeight === 0) return;
            var text = (el.innerText || el.value || el.getAttribute('aria-label') || '').trim();
            if (!text) return;
            var btn = {
                text: text.substring(0, 60),
                type: el.type || '',
                selector: buildSelector(el),
                disabled: el.disabled || el.getAttribute('aria-disabled') === 'true'
            };
            if (el.href) btn.href = el.href.substring(0, 200);
            if (iframeId) btn.iframe = iframeId;
            result.buttons.push(btn);
        });

        // Progress indicator
        var prog = doc.querySelector('[role="progressbar"], .progress-bar, .step-indicator, [data-automation-id*="progress"]');
        if (prog) {
            result.progress = prog.innerText.trim().substring(0, 100) || prog.getAttribute('aria-valuenow') || '';
        }
        var stepText = doc.body.innerText.match(/step\s+\d+\s+(of|\/)\s+\d+/i);
        if (stepText) result.progress = stepText[0];

        // Error messages
        doc.querySelectorAll('[role="alert"], .error, .field-error, .invalid-feedback, .error-message, [data-automation-id*="error"]').forEach(function(el) {
            if ((el.offsetParent !== null || el.clientHeight > 0) && el.innerText.trim()) {
                result.errors.push(el.innerText.trim().substring(0, 200));
            }
        });

        // Visible text summary (first 800 chars)
        result.visible_text_summary = doc.body.innerText.substring(0, 800).replace(/\s+/g, ' ').trim();

        return JSON.stringify(result);
    })();
    """
    raw = chrome_js(js_code, timeout=15)
    try:
        data = json.loads(raw)
        _out(data)
    except (json.JSONDecodeError, TypeError):
        _out({"error": "Failed to parse page DOM", "raw": str(raw)[:500]})


def cmd_screenshot(args):
    """Take a screenshot of the current Chrome window."""
    name = args.name or datetime.now().strftime("%Y%m%d_%H%M%S")
    path = str(SCREENSHOTS_DIR / f"{name}.png")
    subprocess.run(["screencapture", "-x", path], timeout=5)
    _out({"success": True, "path": path})


def cmd_detect_ats(args):
    """Detect which ATS platform is being used based on URL and page source."""
    url = chrome_get_url() or ""
    url_lower = url.lower()

    ats_type = "unknown"
    confidence = "low"

    patterns = {
        "workday": ["myworkdayjobs.com", "myworkday.com", "wd1.", "wd3.", "wd5."],
        "greenhouse": ["greenhouse.io", "boards.greenhouse"],
        "lever": ["lever.co", "jobs.lever"],
        "icims": ["icims.com"],
        "phenom": ["phenom.com", "phenompeople.com", "centerwellcareers.com",
                    "/us/en/apply", "/us/en/job/"],
        "smartrecruiters": ["smartrecruiters.com"],
        "jobvite": ["jobvite.com"],
        "ashby": ["ashbyhq.com"],
        "bamboohr": ["bamboohr.com"],
        "workable": ["workable.com", "apply.workable"],
        "taleo": ["taleo.net"],
        "linkedin": ["linkedin.com/jobs"],
        "jazz": ["applytojob.com", "jazz.co"],
    }

    for ats, urls in patterns.items():
        if any(p in url_lower for p in urls):
            ats_type = ats
            confidence = "high"
            break

    # Source-based fallback
    if ats_type == "unknown":
        try:
            source = chrome_js("document.documentElement.outerHTML.substring(0, 3000)")
            if source:
                source_lower = source.lower()
                for ats, _ in patterns.items():
                    if ats in source_lower:
                        ats_type = ats
                        confidence = "medium"
                        break
        except Exception:
            pass

    _out({"ats_type": ats_type, "confidence": confidence, "url": url})


def cmd_get_url(args):
    """Get current page URL."""
    _out({"url": chrome_get_url()})


def cmd_get_page_text(args):
    """Get all visible text on the page."""
    text = chrome_js("document.body.innerText", timeout=10)
    _out({"text": (text or "")[:5000]})


def cmd_wait_for_load(args):
    """Wait for page to finish loading."""
    timeout = args.timeout or 15
    result = chrome_wait_for_load(timeout=timeout)
    _out({"loaded": result})


# ══════════════════════════════════════════════════════════════════════════════
# FORM INTERACTION COMMANDS
# ══════════════════════════════════════════════════════════════════════════════

def _resolve_element_js(selector):
    """Return JS expression to find an element, handling dotted IDs.
    If selector is like '#foo.bar.baz', use getElementById('foo.bar.baz').
    Otherwise use querySelector normally."""
    es = _esc_js(selector)
    # Detect: starts with # and contains dots that look like ID dots (not class selectors)
    # e.g. #cntryFields.firstName or #experienceData[0].title
    if selector.startswith('#') and '.' in selector[1:]:
        raw_id = selector[1:]  # strip the #
        eid = _esc_js(raw_id)
        return f"(document.getElementById('{eid}') || document.querySelector('{es}'))"
    return f"document.querySelector('{es}')"


def cmd_type_field(args):
    """Type a value into a form field with proper React-compatible event dispatch.
    Strategy: tries native setter first, falls back to execCommand('insertText')
    if the value doesn't stick (common with Phenom, some Ashby fields)."""
    selector = args.selector
    value = args.value
    iframe_id = getattr(args, 'iframe', None)
    es = _esc_js(selector)
    ev = _esc_js(value)
    resolve = _resolve_element_js(selector)

    js_code = f"""
    (function() {{
        var el = {resolve};
        if (!el) return JSON.stringify({{success: false, error: 'Element not found: {es}'}});

        el.scrollIntoView({{block:'center'}});
        el.focus();

        // Strategy 1: Native setter (works for most React apps)
        var win = el.ownerDocument.defaultView || window;
        var setter;
        try {{
            if (el.tagName === 'TEXTAREA') {{
                setter = Object.getOwnPropertyDescriptor(win.HTMLTextAreaElement.prototype, 'value').set;
            }} else {{
                setter = Object.getOwnPropertyDescriptor(win.HTMLInputElement.prototype, 'value').set;
            }}
            setter.call(el, '{ev}');
        }} catch(e) {{}}

        el.dispatchEvent(new Event('input', {{bubbles:true}}));
        el.dispatchEvent(new Event('change', {{bubbles:true}}));

        // Check if value actually stuck
        var method = 'native_setter';
        if (el.value !== '{ev}') {{
            // Strategy 2: execCommand('insertText') — works for Phenom, some Ashby fields
            el.focus();
            el.select();
            document.execCommand('selectAll', false, null);
            document.execCommand('delete', false, null);
            document.execCommand('insertText', false, '{ev}');
            el.dispatchEvent(new Event('input', {{bubbles:true}}));
            el.dispatchEvent(new Event('change', {{bubbles:true}}));
            method = 'execCommand';
        }}

        el.dispatchEvent(new Event('blur', {{bubbles:true}}));

        return JSON.stringify({{success: true, selector: '{es}', value_set: el.value.substring(0, 50), method: method}});
    }})();
    """
    raw = _iframe_js(js_code, iframe_id=iframe_id, timeout=10)
    try:
        _out(json.loads(raw))
    except (json.JSONDecodeError, TypeError):
        _out({"success": False, "error": "JS execution failed", "raw": str(raw)[:200]})
    human_delay(0.2, 0.8)


def cmd_clear_field(args):
    """Clear a form field."""
    resolve = _resolve_element_js(args.selector)
    js_code = f"""
    (function() {{
        var el = {resolve};
        if (!el) return JSON.stringify({{success: false, error: 'Not found'}});
        el.focus();
        el.select();
        document.execCommand('selectAll', false, null);
        document.execCommand('delete', false, null);
        el.value = '';
        el.dispatchEvent(new Event('input', {{bubbles:true}}));
        el.dispatchEvent(new Event('change', {{bubbles:true}}));
        el.dispatchEvent(new Event('blur', {{bubbles:true}}));
        return JSON.stringify({{success: true}});
    }})();
    """
    raw = chrome_js(js_code, timeout=5)
    try:
        _out(json.loads(raw))
    except (json.JSONDecodeError, TypeError):
        _out({"success": False, "error": str(raw)[:200]})


def cmd_click_selector(args):
    """Click an element by CSS selector."""
    es = _esc_js(args.selector)
    resolve = _resolve_element_js(args.selector)
    iframe_id = getattr(args, 'iframe', None)
    js_code = f"""
    (function() {{
        var el = {resolve};
        if (!el) return JSON.stringify({{success: false, error: 'Element not found: {es}'}});
        el.scrollIntoView({{block:'center'}});
        el.click();
        return JSON.stringify({{success: true, text: (el.innerText || el.value || '').trim().substring(0, 60)}});
    }})();
    """
    raw = _iframe_js(js_code, iframe_id=iframe_id, timeout=10)
    try:
        _out(json.loads(raw))
    except (json.JSONDecodeError, TypeError):
        _out({"success": False, "error": str(raw)[:200]})
    human_delay(0.3, 1.0)


def cmd_click_text(args):
    """Click a button or link by its visible text."""
    text = args.text
    iframe_id = getattr(args, 'iframe', None)
    et = _esc_js(text)
    js_code = f"""
    (function() {{
        var target = '{et}'.toLowerCase();
        var elements = document.querySelectorAll('button, a, input[type="submit"], input[type="button"], [role="button"]');
        for (var i = 0; i < elements.length; i++) {{
            var el = elements[i];
            if (el.offsetParent === null && el.clientHeight === 0) continue;
            var t = (el.innerText || el.value || el.getAttribute('aria-label') || '').trim().toLowerCase();
            if (t === target || t.includes(target)) {{
                el.scrollIntoView({{block:'center'}});
                el.click();
                return JSON.stringify({{success: true, text: t.substring(0, 60)}});
            }}
        }}
        return JSON.stringify({{success: false, error: 'Text not found: {et}'}});
    }})();
    """
    raw = _iframe_js(js_code, iframe_id=iframe_id, timeout=10)
    try:
        _out(json.loads(raw))
    except (json.JSONDecodeError, TypeError):
        _out({"success": False, "error": str(raw)[:200]})
    human_delay(0.3, 1.0)


def cmd_select_option(args):
    """Select an option from a <select> dropdown (by value or text, with fuzzy match).
    Dispatches focus/input/change/blur events for maximum framework compatibility."""
    iframe_id = getattr(args, 'iframe', None)
    es = _esc_js(args.selector)
    ev = _esc_js(args.value)
    resolve = _resolve_element_js(args.selector)
    js_code = f"""
    (function() {{
        var el = {resolve};
        if (!el) return JSON.stringify({{success: false, error: 'Select not found: {es}'}});
        if (el.tagName !== 'SELECT') return JSON.stringify({{success: false, error: 'Not a select element'}});

        var target = '{ev}'.toLowerCase();
        var found = false;

        // Exact match by value
        for (var i = 0; i < el.options.length; i++) {{
            if (el.options[i].value.toLowerCase() === target) {{
                el.selectedIndex = i; found = true; break;
            }}
        }}
        // Exact match by text
        if (!found) {{
            for (var i = 0; i < el.options.length; i++) {{
                if (el.options[i].text.trim().toLowerCase() === target) {{
                    el.selectedIndex = i; found = true; break;
                }}
            }}
        }}
        // Fuzzy match by text
        if (!found) {{
            for (var i = 0; i < el.options.length; i++) {{
                if (el.options[i].text.toLowerCase().includes(target)) {{
                    el.selectedIndex = i; found = true; break;
                }}
            }}
        }}

        if (!found) {{
            var avail = Array.from(el.options).map(function(o) {{ return o.text.trim(); }}).slice(0, 20);
            return JSON.stringify({{success: false, error: 'Option not found', available: avail}});
        }}

        // Fire all events for maximum framework compatibility (React, Phenom, Angular)
        el.dispatchEvent(new Event('focus', {{bubbles: true}}));
        el.dispatchEvent(new Event('input', {{bubbles: true}}));
        el.dispatchEvent(new Event('change', {{bubbles: true}}));
        el.dispatchEvent(new Event('blur', {{bubbles: true}}));
        return JSON.stringify({{success: true, selected: el.options[el.selectedIndex].text.trim()}});
    }})();
    """
    raw = _iframe_js(js_code, iframe_id=iframe_id, timeout=10)
    try:
        _out(json.loads(raw))
    except (json.JSONDecodeError, TypeError):
        _out({"success": False, "error": str(raw)[:200]})
    human_delay(0.2, 0.6)


def cmd_scroll(args):
    """Scroll the page up or down."""
    direction = args.direction
    amount = args.amount or 600
    if direction == "up":
        amount = -amount
    chrome_js(f"window.scrollBy(0, {amount})")
    time.sleep(0.3)
    _out({"success": True, "direction": args.direction, "amount": abs(amount)})


def cmd_scroll_to(args):
    """Scroll to bring a specific element into view."""
    resolve = _resolve_element_js(args.selector)
    js_code = f"""
    (function() {{
        var el = {resolve};
        if (!el) return JSON.stringify({{success: false, error: 'Element not found'}});
        el.scrollIntoView({{behavior:'smooth', block:'center'}});
        return JSON.stringify({{success: true}});
    }})();
    """
    raw = chrome_js(js_code, timeout=5)
    try:
        _out(json.loads(raw))
    except (json.JSONDecodeError, TypeError):
        _out({"success": False, "error": str(raw)[:200]})


def cmd_radio_select(args):
    """Select a radio button by group name and value.
    Uses two strategies for clicking:
    1. label[for=radioId] — find the label with for= matching the radio's id, click it (most reliable)
    2. Fallback — set .checked and dispatch events directly"""
    en = _esc_js(args.name)
    ev = _esc_js(args.value)
    js_code = f"""
    (function() {{
        var radios = document.querySelectorAll('input[type="radio"][name="{en}"]');
        if (radios.length === 0) return JSON.stringify({{success: false, error: 'Radio group not found: {en}'}});
        var target = '{ev}'.toLowerCase();
        for (var i = 0; i < radios.length; i++) {{
            var r = radios[i];
            var lbl = '';
            // Get label text — try label[for=id] first, then closest label
            if (r.id) {{
                var forLbl = document.querySelector('label[for="' + r.id + '"]');
                if (forLbl) lbl = forLbl.innerText.trim().toLowerCase();
            }}
            if (!lbl) {{
                var p = r.closest('label');
                if (p) lbl = p.innerText.trim().toLowerCase();
            }}
            if (r.value.toLowerCase() === target || lbl.includes(target)) {{
                // Strategy 1: Click the label[for=id] (most reliable across ATS platforms)
                if (r.id) {{
                    var clickLbl = document.querySelector('label[for="' + r.id + '"]');
                    if (clickLbl) {{
                        clickLbl.click();
                        return JSON.stringify({{success: true, value: r.value, method: 'label_for'}});
                    }}
                }}
                // Strategy 2: Click closest label wrapper
                var wrapLbl = r.closest('label');
                if (wrapLbl) {{
                    wrapLbl.click();
                    return JSON.stringify({{success: true, value: r.value, method: 'label_wrap'}});
                }}
                // Strategy 3: Direct check + events
                r.checked = true;
                r.dispatchEvent(new Event('change', {{bubbles: true}}));
                r.dispatchEvent(new Event('click', {{bubbles: true}}));
                return JSON.stringify({{success: true, value: r.value, method: 'direct'}});
            }}
        }}
        var opts = Array.from(radios).map(function(r) {{
            var lbl = '';
            if (r.id) {{ var l = document.querySelector('label[for="' + r.id + '"]'); if (l) lbl = l.innerText.trim(); }}
            if (!lbl) {{ var p = r.closest('label'); if (p) lbl = p.innerText.trim(); }}
            return r.value + (lbl ? ' (' + lbl + ')' : '');
        }});
        return JSON.stringify({{success: false, error: 'Value not found', available: opts}});
    }})();
    """
    raw = chrome_js(js_code, timeout=10)
    try:
        _out(json.loads(raw))
    except (json.JSONDecodeError, TypeError):
        _out({"success": False, "error": str(raw)[:200]})


def cmd_checkbox(args):
    """Check or uncheck a checkbox."""
    resolve = _resolve_element_js(args.selector)
    action = args.action  # "check" or "uncheck"
    target_state = "true" if action == "check" else "false"
    js_code = f"""
    (function() {{
        var el = {resolve};
        if (!el) return JSON.stringify({{success: false, error: 'Checkbox not found'}});
        if (el.checked !== {target_state}) {{
            el.click();
        }}
        return JSON.stringify({{success: true, checked: el.checked}});
    }})();
    """
    raw = chrome_js(js_code, timeout=5)
    try:
        _out(json.loads(raw))
    except (json.JSONDecodeError, TypeError):
        _out({"success": False, "error": str(raw)[:200]})


def cmd_get_field_value(args):
    """Get the current value of a form field."""
    resolve = _resolve_element_js(args.selector)
    js_code = f"""
    (function() {{
        var el = {resolve};
        if (!el) return JSON.stringify({{success: false, error: 'Not found'}});
        var result = {{success: true, value: el.value || '', tag: el.tagName.toLowerCase(), type: el.type || ''}};
        if (el.type === 'checkbox' || el.type === 'radio') result.checked = el.checked;
        if (el.tagName === 'SELECT') result.selected_text = el.options[el.selectedIndex] ? el.options[el.selectedIndex].text : '';
        return JSON.stringify(result);
    }})();
    """
    raw = chrome_js(js_code, timeout=5)
    try:
        _out(json.loads(raw))
    except (json.JSONDecodeError, TypeError):
        _out({"success": False, "error": str(raw)[:200]})


def cmd_upload_file(args):
    """Upload a file to a file input element via DataTransfer API.
    Supports iframe targeting. Falls back to OS file dialog."""
    selector = args.selector
    file_path = args.file_path
    iframe_id = getattr(args, 'iframe', None)

    if not os.path.isfile(file_path):
        _out({"success": False, "error": f"File not found: {file_path}"})
        return

    filename = os.path.basename(file_path)
    ext = os.path.splitext(filename)[1].lower()
    mime_types = {
        ".pdf": "application/pdf",
        ".doc": "application/msword",
        ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        ".txt": "text/plain",
    }
    mime_type = mime_types.get(ext, "application/octet-stream")

    # Read file as base64
    with open(file_path, "rb") as f:
        file_data = base64.b64encode(f.read()).decode("ascii")

    _err(f"Uploading {filename} ({len(file_data)} chars base64)")

    # Store data in the top-level window (always accessible)
    chunk_size = 40000
    chrome_js("window.__upload_data = '';")
    for i in range(0, len(file_data), chunk_size):
        chunk = file_data[i:i + chunk_size]
        chrome_js(f"window.__upload_data += '{chunk}';")

    es = _esc_js(selector)
    ef = _esc_js(filename)

    # Build the upload JS
    upload_js = f"""
    (function() {{
        var data = (window.parent || window).__upload_data || window.__upload_data;
        if (!data) return JSON.stringify({{success: false, error: 'Upload data not found'}});
        var byteString = atob(data);
        var ab = new ArrayBuffer(byteString.length);
        var ia = new Uint8Array(ab);
        for (var i = 0; i < byteString.length; i++) {{
            ia[i] = byteString.charCodeAt(i);
        }}
        var blob = new Blob([ab], {{type: '{mime_type}'}});
        var file = new File([blob], '{ef}', {{type: '{mime_type}'}});

        var input = document.querySelector('{es}');
        if (!input) return JSON.stringify({{success: false, error: 'File input not found: {es}'}});

        var dt = new DataTransfer();
        dt.items.add(file);
        input.files = dt.files;
        input.dispatchEvent(new Event('change', {{bubbles: true}}));

        try {{ (window.parent || window).__upload_data = ''; }} catch(e) {{}}
        return JSON.stringify({{success: true, filename: '{ef}', size: data.length}});
    }})();
    """
    raw = _iframe_js(upload_js, iframe_id=iframe_id, timeout=30)
    try:
        result = json.loads(raw)
        _out(result)
        if not result.get("success"):
            _err("DataTransfer failed, trying file dialog approach...")
            _upload_via_dialog(selector, file_path)
        else:
            # Some ATS platforms (Phenom) show a native browser alert after upload.
            # Try to dismiss it automatically after a short wait.
            time.sleep(1.5)
            _dismiss_native_alert()
    except (json.JSONDecodeError, TypeError):
        _err("DataTransfer failed, trying file dialog approach...")
        _upload_via_dialog(selector, file_path)


def _dismiss_native_alert():
    """Try to dismiss a native browser alert/confirm dialog (e.g. upload success).
    Uses AppleScript to press Enter, which dismisses OK/default button.
    No-op if no dialog is present."""
    try:
        osascript('''
            tell application "Google Chrome"
                activate
            end tell
            delay 0.3
            tell application "System Events"
                try
                    key code 36
                end try
            end tell
        ''', timeout=5)
        _err("Dismissed native alert (if present)")
    except Exception:
        pass  # No alert present, that's fine


def _upload_via_dialog(selector, file_path):
    """Fallback: click the file input to trigger OS dialog, then type the path."""
    es = _esc_js(selector)
    chrome_js(f"document.querySelector('{es}').click()")
    time.sleep(1.5)

    # Use AppleScript to interact with the file dialog
    # Cmd+Shift+G opens "Go to folder" in the dialog
    try:
        osascript(f'''
            tell application "System Events"
                keystroke "g" using {{command down, shift down}}
                delay 0.5
                keystroke "{file_path}"
                delay 0.3
                key code 36
                delay 0.5
                key code 36
            end tell
        ''', timeout=10)
        time.sleep(1)
        _out({"success": True, "filename": os.path.basename(file_path), "method": "dialog"})
    except Exception as e:
        _out({"success": False, "error": f"Dialog upload failed: {e}"})


# ══════════════════════════════════════════════════════════════════════════════
# LINKEDIN EASY APPLY COMMANDS
# ══════════════════════════════════════════════════════════════════════════════

def cmd_linkedin_extract_dialog(args):
    """Extract form fields from LinkedIn Easy Apply dialog.
    Tries regular DOM first, shadow DOM as fallback (auto-detected).
    Returns structured JSON with all inputs, selects, textareas, radio groups,
    file inputs, buttons, errors, and progress info from the dialog."""
    js_code = """
        var result = {
            dialog_found: true,
            headings: [],
            forms: [],
            buttons: [],
            errors: [],
            progress: ''
        };

        // Progress bar
        var prog = dialog.querySelector('progress, [role=progressbar]');
        if (prog) {
            var val = prog.value || prog.getAttribute('aria-valuenow') || '';
            var max = prog.max || prog.getAttribute('aria-valuemax') || '';
            result.progress = val + '/' + max;
        }
        var stepText = dialog.innerText.match(/step \\d+ of \\d+/i);
        if (stepText) result.progress = stepText[0];

        // Headings
        dialog.querySelectorAll('h1,h2,h3').forEach(function(h) {
            result.headings.push({tag: h.tagName.toLowerCase(), text: h.innerText.trim().substring(0, 100)});
        });

        // Helper: build selector relative to dialog
        function buildSel(el) {
            if (el.id) return '#' + CSS.escape(el.id);
            if (el.getAttribute('data-testid')) return '[data-testid="' + el.getAttribute('data-testid') + '"]';
            if (el.name) {
                var byName = dialog.querySelectorAll('[name="' + CSS.escape(el.name) + '"]');
                if (byName.length === 1) return '[name="' + el.name + '"]';
            }
            if (el.getAttribute('aria-label')) return '[aria-label="' + el.getAttribute('aria-label') + '"]';
            // Fallback: nth-of-type path
            var path = [];
            var cur = el;
            for (var i = 0; i < 5 && cur && cur !== dialog; i++) {
                var tag = cur.tagName.toLowerCase();
                if (cur.id) { path.unshift('#' + CSS.escape(cur.id)); break; }
                var parent = cur.parentElement;
                if (parent) {
                    var sibs = Array.from(parent.children).filter(function(c) { return c.tagName === cur.tagName; });
                    if (sibs.length > 1) tag += ':nth-of-type(' + (sibs.indexOf(cur) + 1) + ')';
                }
                path.unshift(tag);
                cur = parent;
            }
            return path.join(' > ');
        }

        // Helper: get label
        function getLabel(el) {
            if (el.getAttribute('aria-label')) return el.getAttribute('aria-label');
            if (el.getAttribute('aria-labelledby')) {
                var lbl = dialog.querySelector('#' + CSS.escape(el.getAttribute('aria-labelledby')));
                if (lbl) return lbl.innerText.trim();
            }
            if (el.id) {
                var forLbl = dialog.querySelector('label[for="' + CSS.escape(el.id) + '"]');
                if (forLbl) return forLbl.innerText.trim();
            }
            var parentLbl = el.closest('label');
            if (parentLbl) {
                var clone = parentLbl.cloneNode(true);
                clone.querySelectorAll('input,select,textarea').forEach(function(inp) { inp.remove(); });
                var txt = clone.innerText.trim();
                if (txt) return txt;
            }
            // Look for preceding span/label sibling
            var prev = el.previousElementSibling;
            if (prev && (prev.tagName === 'LABEL' || prev.tagName === 'SPAN')) {
                return prev.innerText.trim();
            }
            // Look in parent for label-like elements
            var parent = el.closest('.fb-dash-form-element, .jobs-easy-apply-form-section__grouping');
            if (parent) {
                var lbl = parent.querySelector('label, .fb-dash-form-element__label, span.t-14');
                if (lbl && lbl !== el) return lbl.innerText.trim();
            }
            if (el.placeholder) return el.placeholder;
            if (el.name) return el.name;
            return '';
        }

        // Form fields
        var seenRadios = {};
        dialog.querySelectorAll('input,textarea,select').forEach(function(el) {
            if (el.type === 'hidden') return;
            if (el.offsetParent === null && el.type !== 'file' && el.clientHeight === 0) return;

            var field = {
                tag: el.tagName.toLowerCase(),
                type: el.type || '',
                label: getLabel(el).substring(0, 150),
                selector: buildSel(el),
                value: el.value || '',
                required: el.required || el.getAttribute('aria-required') === 'true'
            };

            if (el.name) field.name = el.name;
            if (el.placeholder) field.placeholder = el.placeholder;
            if (el.getAttribute('role') === 'combobox') field.role = 'combobox';

            if (el.tagName === 'SELECT') {
                field.options = [];
                Array.from(el.options).forEach(function(opt) {
                    if (opt.value !== '' && opt.value !== 'Select an option') {
                        field.options.push({value: opt.value, text: opt.text.trim()});
                    }
                });
            }

            if (el.type === 'radio') {
                var groupName = el.name || el.id;
                if (seenRadios[groupName]) return;
                seenRadios[groupName] = true;
                field.group_options = [];
                var radios = dialog.querySelectorAll('input[name="' + CSS.escape(el.name) + '"]');
                radios.forEach(function(r) {
                    var rLabel = '';
                    var rParent = r.closest('label');
                    if (rParent) {
                        var c = rParent.cloneNode(true);
                        c.querySelectorAll('input').forEach(function(inp) { inp.remove(); });
                        rLabel = c.innerText.trim();
                    }
                    field.group_options.push({value: r.value, label: rLabel, checked: r.checked});
                });
            }

            if (el.type === 'checkbox') field.checked = el.checked;

            result.forms.push(field);
        });

        // Buttons
        dialog.querySelectorAll('button, [role=button]').forEach(function(el) {
            if (el.offsetParent === null && el.clientHeight === 0) return;
            var text = (el.innerText || el.getAttribute('aria-label') || '').trim();
            if (!text) return;
            result.buttons.push({
                text: text.substring(0, 60),
                selector: buildSel(el),
                disabled: el.disabled || el.getAttribute('aria-disabled') === 'true'
            });
        });

        // Errors
        dialog.querySelectorAll('[role=alert], .artdeco-inline-feedback--error, .fb-dash-form-element__error').forEach(function(el) {
            if (el.innerText.trim()) {
                result.errors.push(el.innerText.trim().substring(0, 200));
            }
        });

        // Visible text summary (first 600 chars)
        result.visible_text_summary = dialog.innerText.substring(0, 600).replace(/\\s+/g, ' ').trim();

        return JSON.stringify(result);
    """
    raw = linkedin_dialog_js(js_code, timeout=15)
    try:
        data = json.loads(raw)
        _out(data)
    except (json.JSONDecodeError, TypeError):
        if not linkedin_dialog_exists():
            _out({"dialog_found": False, "error": "No Easy Apply dialog open"})
        else:
            _out({"error": "Failed to parse dialog DOM", "raw": str(raw)[:500]})


def cmd_linkedin_type_combobox(args):
    """Type into a LinkedIn combobox/typeahead field character by character.
    These fields (city, company, school) require keyboard simulation."""
    result = linkedin_type_combobox(args.selector, args.text, timeout=5)
    try:
        _out(json.loads(result))
    except (json.JSONDecodeError, TypeError):
        _out({"success": False, "error": str(result)[:200]})


def cmd_linkedin_click_radio(args):
    """Click a radio button in LinkedIn dialog by its label text.
    Must click labels, NOT inputs — direct radio clicks don't register."""
    result = linkedin_click_radio_label(args.text)
    try:
        _out(json.loads(result))
    except (json.JSONDecodeError, TypeError):
        _out({"success": False, "error": str(result)[:200]})


def cmd_linkedin_dismiss_save_dialog(args):
    """Dismiss the 'Save this application?' dialog that appears when
    screen sleeps during an open Easy Apply dialog.
    Auto-detects regular DOM vs shadow DOM dialog."""
    js_code = """
        // Look for save/discard buttons in the save dialog
        var btns = dialog.querySelectorAll('button');
        var action = '""" + _esc_js(args.action) + """';
        for (var i = 0; i < btns.length; i++) {
            var t = btns[i].innerText.trim().toLowerCase();
            if (action === 'discard' && t.includes('discard')) {
                btns[i].click();
                return JSON.stringify({success: true, action: 'discard'});
            }
            if (action === 'save' && t.includes('save')) {
                btns[i].click();
                return JSON.stringify({success: true, action: 'save'});
            }
        }
        return JSON.stringify({success: false, error: 'Button not found', buttons: Array.from(btns).map(function(b) { return b.innerText.trim(); }).slice(0, 10)});
    """
    raw = linkedin_dialog_js(js_code, timeout=10)
    try:
        _out(json.loads(raw))
    except (json.JSONDecodeError, TypeError):
        _out({"success": False, "error": str(raw)[:200]})


def cmd_wake_screen(args):
    """Wake the screen and bring Chrome to front."""
    wake_screen()
    _out({"success": True})


def cmd_keep_awake(args):
    """Start caffeinate to prevent screen sleep."""
    duration = args.duration or 1800
    pid = keep_screen_awake(duration)
    _out({"success": True, "caffeinate_pid": pid, "duration_sec": duration})


# ══════════════════════════════════════════════════════════════════════════════
# ATS-SPECIFIC HELPERS
# ══════════════════════════════════════════════════════════════════════════════

def cmd_workday_dropdown(args):
    """Handle Workday custom dropdown (not a native <select>).
    Two-step: click to open, then click option by text."""
    es = _esc_js(args.selector)
    ev = _esc_js(args.value)

    # Step 1: Click to open dropdown
    chrome_js(f"document.querySelector('{es}').click()")
    time.sleep(0.5)

    # Step 2: Find and click the option
    js_code = f"""
    (function() {{
        var target = '{ev}'.toLowerCase();
        var options = document.querySelectorAll('[data-automation-id*="option"], li[role="option"], [role="option"], .css-dropdownOption');
        for (var i = 0; i < options.length; i++) {{
            if (options[i].innerText.trim().toLowerCase().includes(target)) {{
                options[i].click();
                return JSON.stringify({{success: true, selected: options[i].innerText.trim().substring(0, 60)}});
            }}
        }}
        var avail = Array.from(options).map(function(o) {{ return o.innerText.trim(); }}).slice(0, 20);
        return JSON.stringify({{success: false, error: 'Option not found in dropdown', available: avail}});
    }})();
    """
    raw = chrome_js(js_code, timeout=10)
    try:
        _out(json.loads(raw))
    except (json.JSONDecodeError, TypeError):
        _out({"success": False, "error": str(raw)[:200]})


# ══════════════════════════════════════════════════════════════════════════════
# QUEUE MANAGEMENT
# ══════════════════════════════════════════════════════════════════════════════

def _load_queue():
    if QUEUE_FILE.exists():
        return json.loads(QUEUE_FILE.read_text())
    return {"version": 1, "jobs": [], "settings": {
        "max_applications_per_session": 10,
        "delay_between_applications_sec": 30,
        "screenshot_every_step": True,
    }}


def _save_queue(data):
    QUEUE_FILE.write_text(json.dumps(data, indent=2))


def cmd_queue_add(args):
    """Add a job to the queue."""
    queue = _load_queue()
    job_id = f"job_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
    job = {
        "id": job_id,
        "url": args.url,
        "company": args.company or "",
        "role": args.role or "",
        "priority": args.priority or 5,
        "status": "pending",
        "added_date": datetime.now().isoformat(),
        "ats_type": "",
        "notes": "",
    }
    queue["jobs"].append(job)
    _save_queue(queue)
    _out({"success": True, "job_id": job_id, "total_pending": sum(1 for j in queue["jobs"] if j["status"] == "pending")})


def cmd_queue_list(args):
    """List jobs in the queue."""
    queue = _load_queue()
    jobs = queue["jobs"]
    if hasattr(args, "status_filter") and args.status_filter:
        jobs = [j for j in jobs if j["status"] == args.status_filter]
    pending = sum(1 for j in queue["jobs"] if j["status"] == "pending")
    _out({"jobs": jobs, "total": len(jobs), "pending": pending})


def cmd_queue_next(args):
    """Get the next pending job from the queue."""
    queue = _load_queue()
    pending = [j for j in queue["jobs"] if j["status"] == "pending"]
    if not pending:
        _out({"success": False, "error": "No pending jobs in queue"})
        return
    # Sort by priority (lower = higher priority)
    pending.sort(key=lambda j: j.get("priority", 5))
    job = pending[0]
    # Mark as in_progress
    for j in queue["jobs"]:
        if j["id"] == job["id"]:
            j["status"] = "in_progress"
            break
    _save_queue(queue)
    _out({"success": True, "job": job})


def cmd_queue_update(args):
    """Update a job's status."""
    queue = _load_queue()
    for j in queue["jobs"]:
        if j["id"] == args.job_id:
            j["status"] = args.status
            _save_queue(queue)
            _out({"success": True, "job_id": args.job_id, "status": args.status})
            return
    _out({"success": False, "error": f"Job not found: {args.job_id}"})


def cmd_queue_remove(args):
    """Remove a job from the queue."""
    queue = _load_queue()
    before = len(queue["jobs"])
    queue["jobs"] = [j for j in queue["jobs"] if j["id"] != args.job_id]
    if len(queue["jobs"]) < before:
        _save_queue(queue)
        _out({"success": True, "removed": args.job_id})
    else:
        _out({"success": False, "error": f"Job not found: {args.job_id}"})


# ══════════════════════════════════════════════════════════════════════════════
# APPLICATION LOG
# ══════════════════════════════════════════════════════════════════════════════

def _load_log():
    if LOG_FILE.exists():
        return json.loads(LOG_FILE.read_text())
    return []


def _save_log(data):
    LOG_FILE.write_text(json.dumps(data, indent=2))


def cmd_log_add(args):
    """Log an application result."""
    log = _load_log()
    entry = {
        "id": f"app_{datetime.now().strftime('%Y%m%d_%H%M%S')}",
        "job_id": args.job_id,
        "status": args.status,
        "completed_at": datetime.now().isoformat(),
        "notes": args.notes or "",
    }
    if args.company:
        entry["company"] = args.company
    if args.title:
        entry["title"] = args.title
    if args.url:
        entry["url"] = args.url
    log.append(entry)
    _save_log(log)
    _out({"success": True, "entry": entry, "total_applications": len(log)})


def cmd_check_applied(args):
    """Check if a job was already applied to by job_id, company, or URL."""
    import re
    log = _load_log()
    query = args.query.strip().lower()
    matches = []

    # Word-boundary pattern for matching in notes (avoids "Meta" matching "Metal")
    word_pattern = re.compile(r'\b' + re.escape(query) + r'\b', re.IGNORECASE)

    for entry in log:
        # Check job_id (exact)
        if entry.get("job_id", "").lower() == query:
            matches.append({"match_type": "job_id", "entry": entry})
            continue
        # Check company name (exact or substring with word boundary)
        company = entry.get("company", "").lower()
        if company and (company == query or query == company
                        or (len(query) >= 3 and word_pattern.search(company))):
            matches.append({"match_type": "company", "entry": entry})
            continue
        # Check URL (substring ok for URLs)
        url = entry.get("url", "").lower()
        if url and query in url:
            matches.append({"match_type": "url", "entry": entry})
            continue
        # Check notes for company name (word boundary only)
        notes = entry.get("notes", "").lower()
        if notes and word_pattern.search(notes):
            matches.append({"match_type": "notes", "entry": entry})
            continue

    _out({
        "applied": len(matches) > 0,
        "matches": len(matches),
        "details": matches[:5],
    })


def cmd_log_list(args):
    """List application log entries."""
    log = _load_log()
    last_n = args.last or len(log)
    entries = log[-last_n:]
    _out({"entries": entries, "total": len(log), "showing": len(entries)})


def cmd_log_stats(args):
    """Show application statistics."""
    log = _load_log()
    stats = {"total": len(log)}
    for entry in log:
        s = entry.get("status", "unknown")
        stats[s] = stats.get(s, 0) + 1
    _out(stats)


# ══════════════════════════════════════════════════════════════════════════════
# APPLICATION RESPONSES — Store form Q&A for each application
# ══════════════════════════════════════════════════════════════════════════════

def _load_responses():
    if RESPONSES_FILE.exists():
        return json.loads(RESPONSES_FILE.read_text())
    return {}


def _save_responses(data):
    RESPONSES_FILE.write_text(json.dumps(data, indent=2))


def cmd_responses_save(args):
    """Save form responses for an application. Responses are JSON: [{"q":"...","a":"..."},...]"""
    responses = _load_responses()
    key = args.company.lower().strip()

    # Parse responses from JSON string
    try:
        qa_list = json.loads(args.responses)
    except json.JSONDecodeError:
        # If not JSON, treat as a single note
        qa_list = [{"q": "notes", "a": args.responses}]

    entry = {
        "company": args.company,
        "title": args.title or "",
        "job_id": args.job_id or "",
        "url": args.url or "",
        "platform": args.platform or "",
        "saved_at": datetime.now().isoformat(),
        "responses": qa_list,
    }

    # Use company+job_id as key to support multiple roles at same company
    entry_key = f"{key}_{args.job_id}" if args.job_id else key
    responses[entry_key] = entry
    _save_responses(responses)
    _out({"success": True, "key": entry_key, "questions_saved": len(qa_list)})


def cmd_responses_get(args):
    """Get saved responses for a company (fuzzy match)."""
    import re
    responses = _load_responses()
    query = args.query.strip().lower()
    matches = []

    for key, entry in responses.items():
        company = entry.get("company", "").lower()
        title = entry.get("title", "").lower()
        if query in key or query in company or query in title:
            matches.append(entry)

    if matches:
        _out({"found": True, "matches": len(matches), "results": matches})
    else:
        _out({"found": False, "matches": 0, "results": []})


def cmd_responses_list(args):
    """List all saved application responses."""
    responses = _load_responses()
    summary = []
    for key, entry in responses.items():
        summary.append({
            "key": key,
            "company": entry.get("company", ""),
            "title": entry.get("title", ""),
            "questions": len(entry.get("responses", [])),
            "saved_at": entry.get("saved_at", ""),
        })
    # Sort by date descending
    summary.sort(key=lambda x: x.get("saved_at", ""), reverse=True)
    last_n = args.last or len(summary)
    _out({"total": len(summary), "entries": summary[:last_n]})


# ══════════════════════════════════════════════════════════════════════════════
# CLI PARSER
# ══════════════════════════════════════════════════════════════════════════════

def main():
    parser = argparse.ArgumentParser(description="Job Application Agent — Browser Toolkit")
    subparsers = parser.add_subparsers(dest="command", help="Command to execute")

    # Core commands
    p = subparsers.add_parser("navigate", help="Navigate to URL")
    p.add_argument("url")
    p.set_defaults(func=cmd_navigate)

    p = subparsers.add_parser("extract_page", help="Extract page DOM as JSON")
    p.set_defaults(func=cmd_extract_page)

    p = subparsers.add_parser("screenshot", help="Take screenshot")
    p.add_argument("--name", default=None)
    p.set_defaults(func=cmd_screenshot)

    p = subparsers.add_parser("detect_ats", help="Detect ATS platform")
    p.set_defaults(func=cmd_detect_ats)

    p = subparsers.add_parser("get_url", help="Get current URL")
    p.set_defaults(func=cmd_get_url)

    p = subparsers.add_parser("get_page_text", help="Get page text content")
    p.set_defaults(func=cmd_get_page_text)

    p = subparsers.add_parser("wait_for_load", help="Wait for page load")
    p.add_argument("--timeout", type=int, default=15)
    p.set_defaults(func=cmd_wait_for_load)

    # Form interaction
    p = subparsers.add_parser("type_field", help="Type into a form field")
    p.add_argument("selector")
    p.add_argument("value")
    p.add_argument("--iframe", default=None, help="Target iframe by id")
    p.set_defaults(func=cmd_type_field)

    p = subparsers.add_parser("clear_field", help="Clear a form field")
    p.add_argument("selector")
    p.add_argument("--iframe", default=None)
    p.set_defaults(func=cmd_clear_field)

    p = subparsers.add_parser("click_selector", help="Click by CSS selector")
    p.add_argument("selector")
    p.add_argument("--iframe", default=None, help="Target iframe by id")
    p.set_defaults(func=cmd_click_selector)

    p = subparsers.add_parser("click_text", help="Click by visible text")
    p.add_argument("text")
    p.add_argument("--iframe", default=None, help="Target iframe by id")
    p.set_defaults(func=cmd_click_text)

    p = subparsers.add_parser("select_option", help="Select dropdown option")
    p.add_argument("selector")
    p.add_argument("value")
    p.add_argument("--iframe", default=None, help="Target iframe by id")
    p.set_defaults(func=cmd_select_option)

    p = subparsers.add_parser("scroll", help="Scroll page")
    p.add_argument("direction", choices=["up", "down"])
    p.add_argument("amount", nargs="?", type=int, default=600, help="Scroll amount in px (default 600)")
    p.set_defaults(func=cmd_scroll)

    p = subparsers.add_parser("scroll_to", help="Scroll to element")
    p.add_argument("selector")
    p.set_defaults(func=cmd_scroll_to)

    p = subparsers.add_parser("radio_select", help="Select radio button")
    p.add_argument("name")
    p.add_argument("value")
    p.set_defaults(func=cmd_radio_select)

    p = subparsers.add_parser("checkbox", help="Check/uncheck checkbox")
    p.add_argument("selector")
    p.add_argument("action", choices=["check", "uncheck"])
    p.set_defaults(func=cmd_checkbox)

    p = subparsers.add_parser("get_field_value", help="Get field value")
    p.add_argument("selector")
    p.set_defaults(func=cmd_get_field_value)

    p = subparsers.add_parser("upload_file", help="Upload file to input")
    p.add_argument("selector")
    p.add_argument("file_path")
    p.add_argument("--iframe", default=None, help="Target iframe by id")
    p.set_defaults(func=cmd_upload_file)

    # LinkedIn Easy Apply
    p = subparsers.add_parser("linkedin_extract_dialog", help="Extract LinkedIn Easy Apply dialog fields")
    p.set_defaults(func=cmd_linkedin_extract_dialog)

    p = subparsers.add_parser("linkedin_type_combobox", help="Type into LinkedIn combobox char-by-char")
    p.add_argument("selector", help="CSS selector relative to dialog")
    p.add_argument("text", help="Text to type")
    p.set_defaults(func=cmd_linkedin_type_combobox)

    p = subparsers.add_parser("linkedin_click_radio", help="Click radio by label text in LinkedIn dialog")
    p.add_argument("text", help="Label text to click")
    p.set_defaults(func=cmd_linkedin_click_radio)

    p = subparsers.add_parser("linkedin_dismiss_save", help="Dismiss 'Save this application?' dialog")
    p.add_argument("action", choices=["save", "discard"])
    p.set_defaults(func=cmd_linkedin_dismiss_save_dialog)

    p = subparsers.add_parser("wake_screen", help="Wake screen and activate Chrome")
    p.set_defaults(func=cmd_wake_screen)

    p = subparsers.add_parser("keep_awake", help="Start caffeinate to prevent sleep")
    p.add_argument("--duration", type=int, default=1800, help="Duration in seconds (default 1800)")
    p.set_defaults(func=cmd_keep_awake)

    # ATS-specific
    p = subparsers.add_parser("workday_dropdown", help="Workday custom dropdown")
    p.add_argument("selector")
    p.add_argument("value")
    p.set_defaults(func=cmd_workday_dropdown)

    # Queue management
    queue_parser = subparsers.add_parser("queue", help="Job queue management")
    queue_sub = queue_parser.add_subparsers(dest="queue_command")

    p = queue_sub.add_parser("add", help="Add job to queue")
    p.add_argument("url")
    p.add_argument("--company", default="")
    p.add_argument("--role", default="")
    p.add_argument("--priority", type=int, default=5)
    p.set_defaults(func=cmd_queue_add)

    p = queue_sub.add_parser("list", help="List queue")
    p.add_argument("--status-filter", default=None)
    p.set_defaults(func=cmd_queue_list)

    p = queue_sub.add_parser("next", help="Get next pending job")
    p.set_defaults(func=cmd_queue_next)

    p = queue_sub.add_parser("update", help="Update job status")
    p.add_argument("job_id")
    p.add_argument("status")
    p.set_defaults(func=cmd_queue_update)

    p = queue_sub.add_parser("remove", help="Remove job from queue")
    p.add_argument("job_id")
    p.set_defaults(func=cmd_queue_remove)

    # Log management
    log_parser = subparsers.add_parser("log", help="Application log")
    log_sub = log_parser.add_subparsers(dest="log_command")

    p = log_sub.add_parser("add", help="Log application")
    p.add_argument("job_id")
    p.add_argument("status")
    p.add_argument("--notes", default="")
    p.add_argument("--company", default="")
    p.add_argument("--title", default="")
    p.add_argument("--url", default="")
    p.set_defaults(func=cmd_log_add)

    p = log_sub.add_parser("list", help="List applications")
    p.add_argument("--last", type=int, default=0)
    p.set_defaults(func=cmd_log_list)

    p = log_sub.add_parser("stats", help="Application statistics")
    p.set_defaults(func=cmd_log_stats)

    p = log_sub.add_parser("check", help="Check if already applied")
    p.add_argument("query", help="Job ID, company name, or URL to check")
    p.set_defaults(func=cmd_check_applied)

    # Responses management — store form Q&A per application
    resp_parser = subparsers.add_parser("responses", help="Application form responses")
    resp_sub = resp_parser.add_subparsers(dest="resp_command")

    p = resp_sub.add_parser("save", help="Save form responses for an application")
    p.add_argument("company", help="Company name")
    p.add_argument("responses", help='JSON array: [{"q":"question","a":"answer"},...]')
    p.add_argument("--title", default="", help="Job title")
    p.add_argument("--job-id", default="", help="Job ID")
    p.add_argument("--url", default="", help="Application URL")
    p.add_argument("--platform", default="", help="Platform (ashby, lever, linkedin, etc)")
    p.set_defaults(func=cmd_responses_save)

    p = resp_sub.add_parser("get", help="Get saved responses for a company")
    p.add_argument("query", help="Company name or keyword to search")
    p.set_defaults(func=cmd_responses_get)

    p = resp_sub.add_parser("list", help="List all saved responses")
    p.add_argument("--last", type=int, default=0, help="Show last N entries")
    p.set_defaults(func=cmd_responses_list)

    args = parser.parse_args()
    if not args.command:
        parser.print_help()
        sys.exit(1)

    if hasattr(args, "func"):
        try:
            args.func(args)
        except Exception as e:
            _out({"success": False, "error": str(e)})
            sys.exit(1)
    else:
        parser.print_help()
        sys.exit(1)


if __name__ == "__main__":
    main()
