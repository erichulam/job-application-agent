#!/usr/bin/env python3
"""
Chrome interaction helpers via AppleScript + JS injection.
Extracted from browser_recorder.py — proven patterns for controlling real Chrome.
"""

import json
import random
import subprocess
import time


def osascript(script, timeout=10):
    """Run an AppleScript and return stdout."""
    r = subprocess.run(
        ["osascript", "-e", script],
        capture_output=True, text=True, timeout=timeout,
    )
    if r.returncode != 0 and r.stderr:
        raise RuntimeError(f"AppleScript error: {r.stderr.strip()}")
    return r.stdout.strip()


def chrome_activate():
    """Bring Chrome to front."""
    osascript('tell application "Google Chrome" to activate')
    time.sleep(0.3)


def chrome_navigate(url, window=1, timeout=30, retries=2):
    """Navigate Chrome's active tab to a URL.
    Uses longer timeout and retries for scheduled (LaunchAgent) runs
    where Chrome may be slow to respond after screen wake."""
    escaped = url.replace("\\", "\\\\").replace('"', '\\"')
    script = f'''
        tell application "Google Chrome"
            set URL of active tab of window {window} to "{escaped}"
        end tell
    '''
    for attempt in range(retries + 1):
        try:
            osascript(script, timeout=timeout)
            return
        except Exception as e:
            if attempt < retries:
                time.sleep(3)
                chrome_activate()
                time.sleep(2)
            else:
                raise


def chrome_js(js_code, window=1, timeout=10):
    """Execute JavaScript in Chrome's active tab and return the result."""
    escaped = js_code.replace("\\", "\\\\").replace('"', '\\"')
    script = f'''
        tell application "Google Chrome"
            tell active tab of window {window}
                execute javascript "{escaped}"
            end tell
        end tell
    '''
    return osascript(script, timeout=timeout)


def chrome_get_url(window=1):
    """Get the current page URL."""
    return chrome_js("location.href", window=window)


def chrome_get_title(window=1):
    """Get the current page title."""
    return chrome_js("document.title", window=window)


def chrome_wait_for_load(window=1, timeout=15):
    """Wait until the page is fully loaded."""
    start = time.time()
    while time.time() - start < timeout:
        try:
            state = chrome_js("document.readyState", window=window)
            if state == "complete":
                return True
        except Exception:
            pass
        time.sleep(0.5)
    return False


def _esc_js(s):
    """Escape a string for embedding in JS inside AppleScript."""
    return (
        s.replace("\\", "\\\\")
        .replace("'", "\\'")
        .replace('"', '\\"')
        .replace("\n", "\\n")
        .replace("\r", "\\r")
        .replace("`", "\\`")
    )


def wait_for_selector(selector, timeout=5, window=1):
    """Poll until a CSS selector exists on the page."""
    escaped = _esc_js(selector)
    start = time.time()
    while time.time() - start < timeout:
        result = chrome_js(f"document.querySelector('{escaped}') ? 'found' : 'not_found'", window=window)
        if result == "found":
            return True
        time.sleep(0.5)
    return False


def wait_for_text(text, timeout=15, window=1):
    """Poll until text appears on the page."""
    escaped = _esc_js(text)
    start = time.time()
    while time.time() - start < timeout:
        result = chrome_js(f"document.body.innerText.includes('{escaped}') ? 'found' : 'not_found'", window=window)
        if result == "found":
            return True
        time.sleep(1)
    return False


def human_delay(min_sec=0.3, max_sec=1.5):
    """Add a random human-like delay between actions."""
    time.sleep(random.uniform(min_sec, max_sec))


# ── Screen Management ────────────────────────────────────────────────────────

def keep_screen_awake(duration=1800):
    """Start caffeinate to prevent screen sleep. Returns the PID.
    Default 30 minutes. Use before long application sessions."""
    r = subprocess.Popen(
        ["caffeinate", "-u", "-t", str(duration)],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    return r.pid


def wake_screen():
    """Wake the screen if it went to sleep and bring Chrome to front.
    Uses caffeinate -u (background) + Escape key + chrome_activate.
    The caffeinate is non-blocking to avoid timeout issues."""
    # Start caffeinate in background — don't wait for it
    try:
        subprocess.Popen(
            ["caffeinate", "-u", "-t", "30"],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
    except Exception:
        pass
    time.sleep(1)
    # Press Escape to dismiss lock screen / wake display
    try:
        osascript('''
            tell application "System Events"
                key code 53
            end tell
        ''', timeout=5)
    except Exception:
        pass
    time.sleep(2)
    chrome_activate()
    time.sleep(1)


# ── LinkedIn Dialog Helpers ───────────────────────────────────────────────────
# As of 2026-02-20, LinkedIn Easy Apply dialog lives in REGULAR DOM,
# NOT shadow DOM.  We check regular DOM first, shadow DOM as fallback.

LINKEDIN_DIALOG_JS = """
(function() {
    // Strategy 1: Regular DOM (current as of Feb 2026)
    var dialog = document.querySelector('[role=dialog]');
    if (dialog) return 'found';
    // Strategy 2: Shadow DOM (legacy — may return in future)
    var outlet = document.getElementById('interop-outlet');
    if (outlet && outlet.shadowRoot) {
        dialog = outlet.shadowRoot.querySelector('[role=dialog]');
        if (dialog) return 'found';
    }
    return null;
})()
"""


def _find_linkedin_dialog():
    """Locate the LinkedIn Easy Apply dialog element.
    Returns a JS expression string that resolves to the dialog element,
    or None if not found.  Tries regular DOM first, shadow DOM fallback."""
    # Check regular DOM
    try:
        result = chrome_js("document.querySelector('[role=dialog]') ? 'regular' : 'none'", timeout=5)
        if result == "regular":
            return "regular"
    except Exception:
        pass
    # Check shadow DOM
    try:
        result = chrome_js("""
            (function() {
                var outlet = document.getElementById('interop-outlet');
                if (outlet && outlet.shadowRoot) {
                    var d = outlet.shadowRoot.querySelector('[role=dialog]');
                    if (d) return 'shadow';
                }
                return 'none';
            })()
        """, timeout=5)
        if result == "shadow":
            return "shadow"
    except Exception:
        pass
    return None


def linkedin_dialog_exists():
    """Check if a LinkedIn Easy Apply dialog is currently open.
    Checks regular DOM first, then shadow DOM as fallback."""
    return _find_linkedin_dialog() is not None


def linkedin_dialog_js(js_body, timeout=10):
    """Execute JS inside the LinkedIn Easy Apply dialog.
    The JS receives `dialog` as the dialog element variable.
    Tries regular DOM first, shadow DOM as fallback.
    Returns the raw result string."""
    mode = _find_linkedin_dialog()
    if mode == "regular":
        wrapper = f"""
        (function() {{
            var dialog = document.querySelector('[role=dialog]');
            if (!dialog) return JSON.stringify({{error: 'no dialog'}});
            {js_body}
        }})()
        """
    elif mode == "shadow":
        wrapper = f"""
        (function() {{
            var outlet = document.getElementById('interop-outlet');
            if (!outlet || !outlet.shadowRoot) return JSON.stringify({{error: 'no shadow root'}});
            var dialog = outlet.shadowRoot.querySelector('[role=dialog]');
            if (!dialog) return JSON.stringify({{error: 'no dialog'}});
            {js_body}
        }})()
        """
    else:
        return json.dumps({"error": "no dialog found (checked regular DOM and shadow DOM)"})
    return chrome_js(wrapper, timeout=timeout)


def linkedin_type_combobox(selector_in_dialog, text, timeout=5):
    """Fill a LinkedIn combobox/typeahead field character by character.
    These fields require KeyboardEvent simulation — just setting value doesn't work.
    selector_in_dialog is a CSS selector relative to the dialog element.
    Works with both regular DOM and shadow DOM dialogs."""
    escaped_sel = _esc_js(selector_in_dialog)
    escaped_text = _esc_js(text)

    # Clear existing value first
    linkedin_dialog_js(f"""
        var inp = dialog.querySelector('{escaped_sel}');
        if (inp) {{
            inp.focus();
            inp.value = '';
            inp.dispatchEvent(new Event('input', {{bubbles:true}}));
        }}
    """)
    time.sleep(0.3)

    # Type character by character
    for char in text:
        ec = _esc_js(char)
        linkedin_dialog_js(f"""
            var inp = dialog.querySelector('{escaped_sel}');
            if (inp) {{
                inp.focus();
                var nativeSetter = Object.getOwnPropertyDescriptor(
                    window.HTMLInputElement.prototype, 'value').set;
                nativeSetter.call(inp, inp.value + '{ec}');
                inp.dispatchEvent(new Event('input', {{bubbles:true}}));
                inp.dispatchEvent(new KeyboardEvent('keydown', {{key:'{ec}', bubbles:true}}));
                inp.dispatchEvent(new KeyboardEvent('keyup', {{key:'{ec}', bubbles:true}}));
            }}
        """)
        time.sleep(0.08)

    # Wait for dropdown options to appear, then click the first one
    time.sleep(1.0)
    result = linkedin_dialog_js(f"""
        var options = dialog.querySelectorAll('[role=option], [role=listbox] li, .basic-typeahead__selectable');
        if (options.length > 0) {{
            options[0].click();
            return JSON.stringify({{success: true, selected: options[0].innerText.trim().substring(0, 60)}});
        }}
        return JSON.stringify({{success: false, error: 'No dropdown options appeared'}});
    """)
    return result


def linkedin_click_radio_label(label_text):
    """Click a radio button in LinkedIn dialog by its label text.
    Uses two strategies:
    1. label[for=radioId] — find radios, get their IDs, click matching label (most reliable)
    2. Text-matching fallback — iterate labels and match by innerText"""
    et = _esc_js(label_text)
    return linkedin_dialog_js(f"""
        var target = '{et}'.toLowerCase();

        // Strategy 1: label[for=radioId] — most reliable
        var radios = dialog.querySelectorAll('input[type=radio]');
        for (var i = 0; i < radios.length; i++) {{
            var r = radios[i];
            if (!r.id) continue;
            var lbl = dialog.querySelector('label[for=\"' + r.id + '\"]');
            if (lbl) {{
                var t = lbl.innerText.trim().toLowerCase();
                if (t === target || t.includes(target)) {{
                    lbl.click();
                    return JSON.stringify({{success: true, clicked: lbl.innerText.trim().substring(0, 60), method: 'label_for'}});
                }}
            }}
        }}

        // Strategy 2: Text-matching fallback
        var labels = dialog.querySelectorAll('label');
        for (var i = 0; i < labels.length; i++) {{
            var t = labels[i].innerText.trim().toLowerCase();
            if (t === target || t.includes(target)) {{
                labels[i].click();
                return JSON.stringify({{success: true, clicked: labels[i].innerText.trim().substring(0, 60), method: 'text_match'}});
            }}
        }}
        return JSON.stringify({{success: false, error: 'Label not found: {et}'}});
    """)
