"""Task 698 step 2: plumb the fast-fault acknowledge input up the PMPS state mover chain.

Temporary helper (not committed). Applies exact-match replacements to TcPOU (XML) files while
preserving CRLF line endings. Every replacement must match exactly once.

Run from the repository root:  python3 patch698b_tmp.py
"""
import sys

ROOT = 'lcls-twincat-motion/Library/POUs/Motion/PMPS/'


def patch(name, pairs):
    path = ROOT + name
    with open(path, 'rb') as fp:
        raw = fp.read()
    text = raw.decode('utf-8')
    if '\r\n' not in text:
        sys.exit('no CRLF in %s' % name)
    text = text.replace('\r\n', '\n')
    for old, new in pairs:
        count = text.count(old)
        if count != 1:
            sys.exit('%s: expected 1 match, got %d for: %r' % (name, count, old[:80]))
        text = text.replace(old, new)
    out = text.replace('\n', '\r\n').encode('utf-8')
    with open(path, 'wb') as fp:
        fp.write(out)
    print('patched %s' % name)


# ---------------------------------------------------------------------------
# FB_StatePMPSEnablesND: forward the acknowledge to every per-motor instance
# ---------------------------------------------------------------------------
patch('FB_StatePMPSEnablesND.TcPOU', [
    (
        """    // Connect from bptm bTransitionAuthorized\n"""
        """    bTransitionAuthorized: BOOL;\n"""
        """END_VAR\n""",
        """    // Connect from bptm bTransitionAuthorized\n"""
        """    bTransitionAuthorized: BOOL;\n"""
        """    // Acknowledge: set to TRUE to clear the latched invalid-goal fast fault of every motor.\n"""
        """    // Each per-motor acknowledge additionally requires that motor to have a valid goal again.\n"""
        """    bReset: BOOL;\n"""
        """END_VAR\n""",
    ),
    (
        """        bTransitionAuthorized:=bTransitionAuthorized,\n"""
        """        bEnabled=>abEnabled[nIter],\n""",
        """        bTransitionAuthorized:=bTransitionAuthorized,\n"""
        """        bReset:=bReset,\n"""
        """        bEnabled=>abEnabled[nIter],\n""",
    ),
])

# ---------------------------------------------------------------------------
# FB_PositionStatePMPSND_Core: forward the acknowledge to the two fault sources
# ---------------------------------------------------------------------------
patch('FB_PositionStatePMPSND_Core.TcPOU', [
    (
        """    // Set this to TRUE to re-read the loaded database immediately (useful for debug)\n"""
        """    bReadDBNow: BOOL;\n"""
        """END_VAR\n""",
        """    // Set this to TRUE to re-read the loaded database immediately (useful for debug)\n"""
        """    bReadDBNow: BOOL;\n"""
        """    // Set this to TRUE to acknowledge and clear the latched PMPS fast faults of this state mover:\n"""
        """    // the invalid-goal faults and the PMPS key-conflict fault. Each of them additionally requires\n"""
        """    // its own source condition to be gone before it will clear.\n"""
        """    bReset: BOOL;\n"""
        """END_VAR\n""",
    ),
    (
        """    bReadNow:=bReadDBNow,\n"""
        """    astDbStateParams=>,\n""",
        """    bReadNow:=bReadDBNow,\n"""
        """    bReset:=bReset,\n"""
        """    astDbStateParams=>,\n""",
    ),
    (
        """    bTransitionAuthorized:=fbMotionBPTM.bTransitionAuthorized,\n"""
        """    abEnabled=>,\n""",
        """    bTransitionAuthorized:=fbMotionBPTM.bTransitionAuthorized,\n"""
        """    bReset:=bReset,\n"""
        """    abEnabled=>,\n""",
    ),
])

# ---------------------------------------------------------------------------
# The 1D, 2D and 3D wrappers: expose the acknowledge and pass it to the core
# ---------------------------------------------------------------------------
VAR_INPUT_OLD = (
    """    // Set this to TRUE to re-read the loaded database immediately (useful for debug)\n"""
    """    bReadDBNow: BOOL;\n"""
    """END_VAR\n"""
)
VAR_INPUT_NEW = (
    """    // Set this to TRUE to re-read the loaded database immediately (useful for debug)\n"""
    """    bReadDBNow: BOOL;\n"""
    """    // Set to TRUE to acknowledge and clear this state mover's latched PMPS fast faults\n"""
    """    // (invalid goal, PMPS key conflict). This is not the same as a motion reset.\n"""
    """    bReset: BOOL;\n"""
    """END_VAR\n"""
)
CALL_OLD = (
    """    bReadDBNow:=bReadDBNow,\n"""
    """    stDbStateParams=>stDbStateParams,\n"""
)
CALL_NEW = (
    """    bReadDBNow:=bReadDBNow,\n"""
    """    bReset:=bReset,\n"""
    """    stDbStateParams=>stDbStateParams,\n"""
)

for name in ('FB_PositionStatePMPS1D.TcPOU', 'FB_PositionStatePMPS2D.TcPOU', 'FB_PositionStatePMPS3D.TcPOU'):
    patch(name, [(VAR_INPUT_OLD, VAR_INPUT_NEW), (CALL_OLD, CALL_NEW)])
