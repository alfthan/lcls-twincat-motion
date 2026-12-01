"""Task 698: latch the two PMPS fast faults and expose an explicit acknowledge input.

Temporary helper (not committed). Applies exact-match replacements to TcPOU (XML) files while
preserving CRLF line endings. Every replacement must match exactly once, otherwise the script
aborts without writing.

Run from the repository root:  python3 patch698_tmp.py
"""
import sys

ROOT = 'lcls-twincat-motion/Library/'


def patch(rel_path, pairs):
    path = ROOT + rel_path
    with open(path, 'rb') as fp:
        raw = fp.read()
    text = raw.decode('utf-8')
    if '\r\n' not in text:
        sys.exit('no CRLF in %s' % rel_path)
    text = text.replace('\r\n', '\n')
    for old, new in pairs:
        count = text.count(old)
        if count != 1:
            sys.exit('%s: expected 1 match, got %d for: %r' % (rel_path, count, old[:80]))
        text = text.replace(old, new)
    out = text.replace('\n', '\r\n').encode('utf-8')
    with open(path, 'wb') as fp:
        fp.write(out)
    print('patched %s' % rel_path)


# ---------------------------------------------------------------------------
# FB_MotionReadPMPSDBND: recompute bError each pass, latch the internal-error FF
# ---------------------------------------------------------------------------
patch('POUs/Motion/PMPS/FB_MotionReadPMPSDBND.TcPOU', [
    (
        """    This will also re-read in the event that the input position state keys change in any way,\n"""
        """    provided that we've read once before.\n""" """*)\n""",
        """    This will also re-read in the event that the input position state keys change in any way,\n"""
        """    provided that we've read once before.\n"""
        """\n"""
        """    The internal-error fast fault (conflicting or duplicated PMPS keys) is latched: it does not\n"""
        """    auto-reset. Every key-selection pass recomputes bError, so fixing the keys clears bError on\n"""
        """    its own, but the fast fault itself clears only when the caller acknowledges it with bReset.\n"""
        """    A programmer error therefore stays visible until someone deliberately dismisses it, and the\n"""
        """    beam can be restored without a controller restart.\n"""
        """*)\n""",
    ),
    (
        """    // For debug: set this to TRUE in online mode to read the database immediately.\n"""
        """    bReadNow: BOOL;\n"""
        """END_VAR\n""",
        """    // For debug: set this to TRUE in online mode to read the database immediately.\n"""
        """    bReadNow: BOOL;\n"""
        """    // Acknowledge: set to TRUE to clear the latched internal-error fast fault.\n"""
        """    // Only honored while the key selection is conflict-free (NOT bError), so the fault can never\n"""
        """    // be dismissed while the programmer error is still present.\n"""
        """    bReset: BOOL;\n"""
        """END_VAR\n""",
    ),
    (
        """    // This will be set to TRUE if there was an error reading from the database.\n"""
        """    bError: BOOL;\n""",
        """    // TRUE if the current key selection is invalid (conflicting or duplicated PMPS keys).\n"""
        """    // Recomputed during every key-selection pass, so it drops out once the keys are fixed.\n"""
        """    bError: BOOL;\n""",
    ),
    (
        """ffError(\n"""
        """    i_xOK:=NOT bError,\n"""
        """    i_xAutoReset:=TRUE,\n""",
        """ffError(\n"""
        """    i_xOK:=NOT bError,\n"""
        """    // Latching fault: it never clears on its own. Acknowledge with bReset once the key selection\n"""
        """    // is conflict-free, which is the verified-good configuration for this state mover.\n"""
        """    i_xAutoReset:=FALSE,\n"""
        """    i_xReset:=bReset AND NOT bError,\n""",
    ),
    (
        """// Fill the lookup key information in astDbStateParams based on the strings from astPositionState and sTransitionKey.\n"""
        """\n"""
        """// Start by emptying any pre-existing values\n""",
        """// Fill the lookup key information in astDbStateParams based on the strings from astPositionState and sTransitionKey.\n"""
        """\n"""
        """// Recompute the error state from scratch on every pass: a fixed configuration must be able to\n"""
        """// clear bError, because the latched fast fault is only acknowledged while NOT bError.\n"""
        """bError := FALSE;\n"""
        """\n"""
        """// Start by emptying any pre-existing values\n""",
    ),
])

# ---------------------------------------------------------------------------
# FB_StatePMPSEnables: latch the invalid-goal FF and require an acknowledge
# ---------------------------------------------------------------------------
patch('POUs/Motion/PMPS/FB_StatePMPSEnables.TcPOU', [
    (
        """    With no goals or other strange states, the motor is permitted to move in either direction\n"""
        """    to help restore it to a known position.\n"""
        """*)\n""",
        """    With no goals or other strange states, the motor is permitted to move in either direction\n"""
        """    to help restore it to a known position.\n"""
        """\n"""
        """    The invalid-goal fast fault is latched: it does not auto-reset, so an invalid goal stays\n"""
        """    visible until the caller acknowledges it with bReset. The acknowledge is only honored once a\n"""
        """    valid goal is back (bValidGoal), which is the state where the virtual limits this block\n"""
        """    enforces are known to be correct again.\n"""
        """*)\n""",
    ),
    (
        """    // Connect to the BPTM\n"""
        """    bTransitionAuthorized: BOOL;\n"""
        """END_VAR\n""",
        """    // Connect to the BPTM\n"""
        """    bTransitionAuthorized: BOOL;\n"""
        """    // Acknowledge: set to TRUE to clear the latched invalid-goal fast fault.\n"""
        """    // Only honored while a valid goal is present (bValidGoal).\n"""
        """    bReset: BOOL;\n"""
        """END_VAR\n""",
    ),
    (
        """ffNoGoal(\n"""
        """    i_xOK:=bValidGoal,\n"""
        """    i_xAutoReset:=TRUE,\n""",
        """ffNoGoal(\n"""
        """    i_xOK:=bValidGoal,\n"""
        """    // Latching fault: it never clears on its own. Acknowledge with bReset once a valid goal is back,\n"""
        """    // which is the state where the virtual limits are once again trustworthy.\n"""
        """    i_xAutoReset:=FALSE,\n"""
        """    i_xReset:=bReset AND bValidGoal,\n""",
    ),
])
