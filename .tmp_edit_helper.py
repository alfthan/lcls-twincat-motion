# -*- coding: utf-8 -*-
"""Rewrite FB_MotionStageSetAndMoveHelper.TcPOU with setpoint validation.

Preserves UTF-8 BOM and CRLF line endings and the absence of a trailing newline.
"""
import io
import os

PATH = os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    "lcls-twincat-motion", "Library", "Tests", "Helpers",
    "FB_MotionStageSetAndMoveHelper.TcPOU",
)

DECLARATION = """FUNCTION_BLOCK FB_MotionStageSetAndMoveHelper
(*
    Set an stMotionStage to a start position, then cause a move.
    On the rising edge of bExecute the errors are cleared, the user enable is set
    to FALSE, the position is set, and a move towards the goal is commanded.

    The motion stage should have its own FB_MotionStage or some stand-in for it
    running on the outside of this FB.

    Objectives:
    - Drive an axis through "set position, then move" for the sake of a unit
      test, exposing the progress on the outputs so the test can wait on it.
    - Validate the requested setpoints (fStartPosition, fGoalPosition and
      fVelocity) against the limits configured for the axis in the numerical
      controller before anything is written to the hardware, so that an
      out-of-range value is rejected instead of commanding travel past the
      axis soft limits or an excessive speed.

    Usage:
    - Fill in fStartPosition, fGoalPosition and fVelocity, then raise bExecute.
    - bError and sErrorMessage report both a rejected setpoint and a motor
      fault. A rejection is latched, so it is not lost when bExecute drops, and
      it is cleared by a rising edge on bReset or by the next request whose
      setpoints pass the checks.

    History:
    - 2026-12-01: validate the requested setpoints against the configured axis
      limits before commanding hardware (audit finding #1363).
*)
VAR_INPUT
    // Begin on rising edge, stop on falling edge.
    bExecute: BOOL;
    // The position to set the motor to
    fStartPosition: LREAL;
    // The goal to move the motor towards
    fGoalPosition: LREAL;
    // The velocity to move at
    fVelocity: LREAL;
    // The allowable deviation from the goal position to be considered done moving.
    fDelta: LREAL;
    // On rising edge, clear a latched rejected-setpoint error
    bReset: BOOL;
END_VAR
VAR_IN_OUT
    // The motion stage to set and move
    stMotionStage: ST_MotionStage;
END_VAR
VAR_OUTPUT
    // Goes to TRUE once the motor has no errors and is deactivated.
    bResetDone: BOOL;
    // Goes to TRUE once the set position completes.
    bSetDone: BOOL;
    // Goes to TRUE once the motor begins moving.
    bMotionStarted: BOOL;
    // Goes to TRUE once the motor reaches its destination.
    bMoveDone: BOOL;
    // Goes to TRUE if a requested setpoint was rejected or the motor is in an error state.
    bError: BOOL;
    // Message identifying a rejected setpoint or the current motor error.
    sErrorMessage: STRING;
END_VAR
VAR
    // Rising edge of bExecute, starts a new set-and-move request.
    rtExec: R_TRIG;
    // Rising edge of bReset, clears a latched rejected setpoint.
    rtReset: R_TRIG;
    // Places the axis at fStartPosition.
    mcSetPos: MC_SetPosition;
    // TRUE if the most recent request passed the setpoint checks.
    bSetpointsValid: BOOL;
    // Latched: the most recent request was outside the configured axis limits.
    bSetpointRejected: BOOL;
    // Message that explains why the most recent request was rejected.
    sSetpointError: STRING;
END_VAR
"""

IMPLEMENTATION = """rtExec(CLK:=bExecute);
rtReset(CLK:=bReset);

IF rtReset.Q THEN
    bSetpointRejected := FALSE;
    sSetpointError := '';
END_IF

IF rtExec.Q THEN
    // Check the requested setpoints against the configured axis limits before
    // anything is written to the hardware
    bSetpointsValid := ValidateSetpoints();
    IF bSetpointsValid THEN
        // A validated request is a known-safe state to clear an older rejection
        bSetpointRejected := FALSE;
        sSetpointError := '';
    ELSE
        bSetpointRejected := TRUE;
    END_IF

    stMotionStage.bReset := TRUE;
    stMotionStage.bEnable := FALSE;
    stMotionStage.nEnableMode := E_StageEnableMode.NEVER;
    mcSetPos(
        Axis:=stMotionStage.Axis,
        Execute:=FALSE
    );
    bResetDone := FALSE;
    bSetDone := FALSE;
    bMotionStarted := FALSE;
    bMoveDone := FALSE;
END_IF

bResetDone := NOT stMotionStage.bError AND NOT stMotionStage.bBusy AND NOT bSetpointRejected;
bMoveDone := stMotionStage.Axis.NcToPlc.ActPos <= fGoalPosition + fDelta AND
             stMotionStage.Axis.NcToPlc.ActPos >= fGoalPosition - fDelta;

IF bSetpointRejected THEN
    // Refuse the request: command nothing and leave the axis where it is
    stMotionStage.bEnable := FALSE;
    bSetDone := FALSE;
    bMotionStarted := FALSE;
    bMoveDone := FALSE;
ELSIF NOT bSetDone THEN
    stMotionStage.bReset := TRUE;
    stMotionStage.bEnable := FALSE;
    IF stMotionStage.stAxisStatus.fActPosition <> fStartPosition THEN
        mcSetPos(
            Axis:=stMotionStage.Axis,
            Execute:=NOT mcSetPos.Execute,
            Position:=fStartPosition,
            Mode:=FALSE,
            Done=>
        );
    ELSE
        bSetDone := TRUE;
    END_IF
ELSE
    stMotionStage.bEnable := TRUE;
    IF NOT bMotionStarted AND NOT stMotionStage.Axis.Status.Disabled THEN
        // Every setpoint below has been validated against the configured limits
        stMotionStage.fPosition := fGoalPosition;
        stMotionStage.fVelocity := fVelocity;
        stMotionStage.bMoveCmd := TRUE;
        bMotionStarted := TRUE;
    END_IF
END_IF

IF bMoveDone THEN
    stMotionStage.bReset := TRUE;
END_IF

// A rejected setpoint is reported on the same outputs as a motor fault
bError := bSetpointRejected OR stMotionStage.bError;
IF bSetpointRejected THEN
    sErrorMessage := sSetpointError;
ELSE
    sErrorMessage := stMotionStage.sErrorMessage;
END_IF
"""

VALIDATE_DECL = """
METHOD PRIVATE ValidateSetpoints : BOOL
(*
    Check the requested setpoints against the limits that are configured for the
    axis in stMotionStage.

    Returns TRUE if the request may be commanded. Returns FALSE and fills in
    sSetpointError if a position is not a number, if a position is outside the
    enabled axis soft limits, or if the velocity is not a usable positive speed
    within the configured maximum.

    A limit that is not configured is not checked, because there is nothing to
    compare the request against: a soft end whose control bit is not set, and a
    maximum that still reads zero because the NC parameters have not been read
    yet (bAxisParamsInit is FALSE).
*)
VAR
    // TRUE if the request moves the axis, so that a velocity is required
    bMoveRequested: BOOL;
END_VAR
"""

VALIDATE_IMPL = """ValidateSetpoints := FALSE;

// A position that is not a number can never be commanded. Written as a negated
// comparison because a NaN is not equal to anything, itself included.
IF NOT (fStartPosition = fStartPosition) THEN
    sSetpointError := 'Rejected request: start position is not a number';
    RETURN;
END_IF
IF NOT (fGoalPosition = fGoalPosition) THEN
    sSetpointError := 'Rejected request: goal position is not a number';
    RETURN;
END_IF
IF NOT (fVelocity = fVelocity) THEN
    sSetpointError := 'Rejected request: velocity is not a number';
    RETURN;
END_IF

bMoveRequested := fStartPosition <> fGoalPosition;

// A move needs a usable positive speed, otherwise the axis cannot follow its
// trajectory. A velocity of zero is fine only when the axis is not asked to move.
IF bMoveRequested AND NOT (fVelocity > 0) THEN
    sSetpointError := 'Rejected request: velocity is not a positive number';
    RETURN;
END_IF

// The requested speed must stay within the configured maximum
IF stMotionStage.bAxisParamsInit AND
   stMotionStage.stAxisParameters.fVeloMaximum > 0 AND
   NOT (fVelocity <= stMotionStage.stAxisParameters.fVeloMaximum) THEN
    sSetpointError := CONCAT(
        'Rejected request: velocity above configured maximum ',
        LREAL_TO_STRING(stMotionStage.stAxisParameters.fVeloMaximum)
    );
    RETURN;
END_IF

// Both positions must stay inside the enabled axis soft limits, which is also
// where the physical span of the stage ends
IF stMotionStage.bAxisParamsInit AND
   stMotionStage.stAxisParameters.bEncEnableSoftEndMinControl.0 AND
   NOT (fStartPosition >= stMotionStage.stAxisParameters.fEncSoftEndMin) THEN
    sSetpointError := CONCAT(
        'Rejected request: start position below configured lower limit ',
        LREAL_TO_STRING(stMotionStage.stAxisParameters.fEncSoftEndMin)
    );
    RETURN;
END_IF
IF stMotionStage.bAxisParamsInit AND
   stMotionStage.stAxisParameters.bEncEnableSoftEndMaxControl.0 AND
   NOT (fStartPosition <= stMotionStage.stAxisParameters.fEncSoftEndMax) THEN
    sSetpointError := CONCAT(
        'Rejected request: start position above configured upper limit ',
        LREAL_TO_STRING(stMotionStage.stAxisParameters.fEncSoftEndMax)
    );
    RETURN;
END_IF
IF stMotionStage.bAxisParamsInit AND
   stMotionStage.stAxisParameters.bEncEnableSoftEndMinControl.0 AND
   NOT (fGoalPosition >= stMotionStage.stAxisParameters.fEncSoftEndMin) THEN
    sSetpointError := CONCAT(
        'Rejected request: goal position below configured lower limit ',
        LREAL_TO_STRING(stMotionStage.stAxisParameters.fEncSoftEndMin)
    );
    RETURN;
END_IF
IF stMotionStage.bAxisParamsInit AND
   stMotionStage.stAxisParameters.bEncEnableSoftEndMaxControl.0 AND
   NOT (fGoalPosition <= stMotionStage.stAxisParameters.fEncSoftEndMax) THEN
    sSetpointError := CONCAT(
        'Rejected request: goal position above configured upper limit ',
        LREAL_TO_STRING(stMotionStage.stAxisParameters.fEncSoftEndMax)
    );
    RETURN;
END_IF

sSetpointError := '';
ValidateSetpoints := TRUE;
"""

RESET_DECL = """
METHOD PUBLIC Reset
(*
    Return this helper to its start state and put the motion stage into a safe,
    deactivated state.

    Also clears a latched rejected-setpoint error, so that the helper can be
    reused after an out-of-range request.
*)
VAR_IN_OUT
    // The motion stage to return to the reset state
    stMotionStage : ST_MotionStage;
END_VAR
"""

RESET_IMPL = """
rtExec(CLK:=FALSE);
rtReset(CLK:=FALSE);

stMotionStage.bReset := FALSE;
stMotionStage.bEnable := FALSE;
stMotionStage.nEnableMode := E_StageEnableMode.NEVER;
mcSetPos(
    Axis:=stMotionStage.Axis,
    Execute:=FALSE
);
bResetDone := FALSE;
bSetDone := FALSE;
bMotionStarted := FALSE;
bMoveDone := FALSE;
bError := FALSE;
sErrorMessage := '';
bSetpointsValid := FALSE;
bSetpointRejected := FALSE;
sSetpointError := '';
"""


def cdata(text):
    return "<![CDATA[" + text.replace("\r\n", "\n").replace("\n", "\r\n") + "]]>"


def main():
    with open(PATH, "rb") as fp:
        raw = fp.read()
    assert raw.startswith(b"\xef\xbb\xbf"), "expected UTF-8 BOM"
    text = raw.decode("utf-8-sig")
    lf = text.replace("\r\n", "\n")

    lines = []
    lines.append('<?xml version="1.0" encoding="utf-8"?>')
    lines.append('<TcPlcObject Version="1.1.0.1">')
    lines.append('  <POU Name="FB_MotionStageSetAndMoveHelper" Id="{d7e042f5-46bb-44d9-bf49-77a017ae9e25}" SpecialFunc="None">')
    lines.append("    <Declaration>" + cdata(DECLARATION) + "</Declaration>")
    lines.append("    <Implementation>")
    lines.append("      <ST>" + cdata(IMPLEMENTATION) + "</ST>")
    lines.append("    </Implementation>")
    lines.append('    <Method Name="Reset" Id="{099bbc37-1b9e-476a-b5a9-5f8f1f38a75e}">')
    lines.append("      <Declaration>" + cdata(RESET_DECL) + "</Declaration>")
    lines.append("      <Implementation>")
    lines.append("        <ST>" + cdata(RESET_IMPL) + "</ST>")
    lines.append("      </Implementation>")
    lines.append("    </Method>")
    lines.append('    <Method Name="ValidateSetpoints" Id="{c685a55b-5c4a-4301-8f6d-cde1c2950f88}">')
    lines.append("      <Declaration>" + cdata(VALIDATE_DECL) + "</Declaration>")
    lines.append("      <Implementation>")
    lines.append("        <ST>" + cdata(VALIDATE_IMPL) + "</ST>")
    lines.append("      </Implementation>")
    lines.append("    </Method>")
    lines.append("  </POU>")
    lines.append("</TcPlcObject>")

    out = "\r\n".join(lines)
    with open(PATH, "wb") as fp:
        fp.write(b"\xef\xbb\xbf" + out.encode("utf-8"))
    print("wrote", PATH, len(out), "chars")


if __name__ == "__main__":
    main()
