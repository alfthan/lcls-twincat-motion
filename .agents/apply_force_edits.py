"""One-shot helper: apply the bForceSequentialSDOs qualification edits.

Reads each TcPOU as text (universal newlines), asserts every anchor string
occurs exactly once, replaces it, and writes the file back as UTF-8 with BOM
and CRLF line endings to match the repository convention (*.TcPOU eol=crlf).
"""
import io
import sys

BASE = "lcls-twincat-motion/Library/POUs/Motion/DS402/MCS2/"

EDITS = {
    "FB_WriteHomeParameters.TcPOU": [
        (
            "// Set bForceSequentialSDOs TRUE (debug) to enforce sequential behavior at any time.\n",
            "// The debug request bForceSequentialSDOs re-runs one sequential sweep. It is\n"
            "// qualified, one-shot and self-clearing (see FB_MCS2ForceSweepRequest), so a\n"
            "// forgotten request cannot keep the block in sequential mode.\n",
        ),
        (
            "    nHomingStep : (IDLE := 0, VELO_FAST := 1, VELO_SLOW := 2, ACC := 3, OFFSET := 4, REF_OPT := 5, DONE := 10, ERROR := -1) := IDLE;\n"
            "    bForceSequentialSDOs : BOOL := FALSE;\n",
            "    nHomingStep : (IDLE := 0, VELO_FAST := 1, VELO_SLOW := 2, ACC := 3, OFFSET := 4, REF_OPT := 5, DONE := 10, ERROR := -1) := IDLE;\n"
            "    // Debug request for one extra sequential sweep. It is honoured only\n"
            "    // after its qualification time and dropped automatically\n"
            "    // (see FB_MCS2ForceSweepRequest).\n"
            "    bForceSequentialSDOs : BOOL := FALSE;\n"
            "    // Qualifies, one-shots and self-clears bForceSequentialSDOs.\n"
            "    fbForceSweep : FB_MCS2ForceSweepRequest;\n",
        ),
        (
            "    tonStartUp(\n"
            "        IN := bEnable AND NOT bHomingParamsSet,\n"
            "        PT := T#4S\n"
            "    );\n"
            "\n"
            "    IF NOT tonStartUp.Q AND nHomingStep <> IDLE AND NOT bForceSequentialSDOs THEN\n",
            "    tonStartUp(\n"
            "        IN := bEnable AND NOT bHomingParamsSet,\n"
            "        PT := T#4S\n"
            "    );\n"
            "\n"
            "    // Debug force: qualified, one-shot and self-clearing. Its bActive flag\n"
            "    // replaces the raw request below, so the request can never latch the\n"
            "    // block in sequential mode.\n"
            "    fbForceSweep(\n"
            "        bRequest  := bForceSequentialSDOs,\n"
            "        bPermit   := bEnable AND nHomingStep <> ERROR,\n"
            "        bFinished := (nHomingStep = DONE) OR (nHomingStep = ERROR)\n"
            "    );\n"
            "    IF fbForceSweep.bTrigger THEN\n"
            "        nHomingStep := IDLE;\n"
            "    END_IF\n"
            "\n"
            "    IF NOT tonStartUp.Q AND nHomingStep <> IDLE AND NOT fbForceSweep.bActive THEN\n",
        ),
        (
            "    IF tonStartUp.Q OR bForceSequentialSDOs THEN\n",
            "    IF tonStartUp.Q OR fbForceSweep.bActive THEN\n",
        ),
    ],
    "FB_WriteCalibrationParameters.TcPOU": [
        (
            "// Sequential trigger (bCalibParamStep statemachine) is used at startup or force, otherwise parallel/on-demand.\n",
            "// Sequential trigger (bCalibParamStep statemachine) is used at startup or on a\n"
            "// debug force, otherwise parallel/on-demand. The debug force is qualified,\n"
            "// one-shot and self-clearing (see FB_MCS2ForceSweepRequest).\n",
        ),
        (
            "    nCalibParamStep : (IDLE := 0, CALIBOPTS := 1, DONE := 10, ERROR := -1) := IDLE;\n"
            "    bForceSequentialSDOs : BOOL := FALSE;\n",
            "    nCalibParamStep : (IDLE := 0, CALIBOPTS := 1, DONE := 10, ERROR := -1) := IDLE;\n"
            "    // Debug request for one extra sequential sweep. It is honoured only\n"
            "    // after its qualification time and dropped automatically\n"
            "    // (see FB_MCS2ForceSweepRequest).\n"
            "    bForceSequentialSDOs : BOOL := FALSE;\n"
            "    // Qualifies, one-shots and self-clears bForceSequentialSDOs.\n"
            "    fbForceSweep : FB_MCS2ForceSweepRequest;\n",
        ),
        (
            "    tonStartUp(\n"
            "        IN := bEnable AND NOT bCalibrationsParamsSet,\n"
            "        PT := T#6S\n"
            "    );\n"
            "\n"
            "    // Reset sequence if startup timer hasn't fired and not forcing sequential SDOs\n"
            "    IF NOT tonStartUp.Q AND nCalibParamStep <> IDLE AND NOT bForceSequentialSDOs THEN\n",
            "    tonStartUp(\n"
            "        IN := bEnable AND NOT bCalibrationsParamsSet,\n"
            "        PT := T#6S\n"
            "    );\n"
            "\n"
            "    // Debug force: qualified, one-shot and self-clearing. Its bActive flag\n"
            "    // replaces the raw request below, so the request can never latch the\n"
            "    // block in sequential mode.\n"
            "    fbForceSweep(\n"
            "        bRequest  := bForceSequentialSDOs,\n"
            "        bPermit   := bEnable AND nCalibParamStep <> ERROR,\n"
            "        bFinished := (nCalibParamStep = DONE) OR (nCalibParamStep = ERROR)\n"
            "    );\n"
            "    IF fbForceSweep.bTrigger THEN\n"
            "        nCalibParamStep := IDLE;\n"
            "    END_IF\n"
            "\n"
            "    // Reset sequence if startup timer hasn't fired and not forcing sequential SDOs\n"
            "    IF NOT tonStartUp.Q AND nCalibParamStep <> IDLE AND NOT fbForceSweep.bActive THEN\n",
        ),
        (
            "    IF tonStartUp.Q OR bForceSequentialSDOs THEN\n",
            "    IF tonStartUp.Q OR fbForceSweep.bActive THEN\n",
        ),
    ],
    "FB_WriteStepModeParameters.TcPOU": [
        (
            "// Sequential SDOs at startup or when forced; parallel writes otherwise (mirrors Homing Params block).\n",
            "// Sequential SDOs at startup or on a qualified debug force; parallel writes\n"
            "// otherwise (mirrors Homing Params block). The force is one-shot and\n"
            "// self-clearing (see FB_MCS2ForceSweepRequest).\n",
        ),
        (
            "    nJogParamStep : (IDLE := 0, STEPS := 1, AMP := 2, FREQ := 3, DONE := 10, ERROR := -1) := IDLE;\n"
            "    bForceSequentialSDOs : BOOL := FALSE;\n",
            "    nJogParamStep : (IDLE := 0, STEPS := 1, AMP := 2, FREQ := 3, DONE := 10, ERROR := -1) := IDLE;\n"
            "    // Debug request for one extra sequential sweep. It is honoured only\n"
            "    // after its qualification time and dropped automatically\n"
            "    // (see FB_MCS2ForceSweepRequest).\n"
            "    bForceSequentialSDOs : BOOL := FALSE;\n"
            "    // Qualifies, one-shots and self-clears bForceSequentialSDOs.\n"
            "    fbForceSweep : FB_MCS2ForceSweepRequest;\n",
        ),
        (
            "    tonStartUp(\n"
            "        IN := bEnable AND NOT bStepModeParamsSet,\n"
            "        PT := T#5S\n"
            "    );\n"
            "\n"
            "    // Reset sequence if startup timer hasn't fired and not forcing sequential SDOs\n"
            "    IF NOT tonStartUp.Q AND nJogParamStep <> IDLE AND NOT bForceSequentialSDOs THEN\n",
            "    tonStartUp(\n"
            "        IN := bEnable AND NOT bStepModeParamsSet,\n"
            "        PT := T#5S\n"
            "    );\n"
            "\n"
            "    // Debug force: qualified, one-shot and self-clearing. Its bActive flag\n"
            "    // replaces the raw request below, so the request can never latch the\n"
            "    // block in sequential mode.\n"
            "    fbForceSweep(\n"
            "        bRequest  := bForceSequentialSDOs,\n"
            "        bPermit   := bEnable AND nJogParamStep <> ERROR,\n"
            "        bFinished := (nJogParamStep = DONE) OR (nJogParamStep = ERROR)\n"
            "    );\n"
            "    IF fbForceSweep.bTrigger THEN\n"
            "        nJogParamStep := IDLE;\n"
            "    END_IF\n"
            "\n"
            "    // Reset sequence if startup timer hasn't fired and not forcing sequential SDOs\n"
            "    IF NOT tonStartUp.Q AND nJogParamStep <> IDLE AND NOT fbForceSweep.bActive THEN\n",
        ),
        (
            "    IF tonStartUp.Q OR bForceSequentialSDOs THEN\n",
            "    IF tonStartUp.Q OR fbForceSweep.bActive THEN\n",
        ),
    ],
}

failures = 0
for name, edits in EDITS.items():
    path = BASE + name
    with io.open(path, "r", encoding="utf-8-sig", newline="") as handle:
        text = handle.read().replace("\r\n", "\n")
    for old, new in edits:
        count = text.count(old)
        if count != 1:
            print("FAIL %s: anchor found %d times: %r" % (name, count, old[:70]))
            failures += 1
            continue
        text = text.replace(old, new)
    if failures == 0:
        with io.open(path, "w", encoding="utf-8-sig", newline="") as handle:
            handle.write(text.replace("\n", "\r\n"))
        print("OK   %s" % name)

sys.exit(1 if failures else 0)
