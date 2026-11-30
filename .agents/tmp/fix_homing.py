import io, sys

path = "lcls-twincat-motion/Library/POUs/Motion/FB_MotionHoming.TcPOU"
raw = open(path, "rb").read()
crlf = b"\r\n" in raw
text = raw.replace(b"\r\n", b"\n").decode("utf-8")


def rep(old, new, count=1):
    global text
    n = text.count(old)
    if n != count:
        sys.exit("expected %d match(es), found %d for:\n%r" % (count, n, old))
    text = text.replace(old, new)


# 1. Add the bReset input.
rep(
    "VAR_INPUT\n    bExecute: BOOL;\nEND_VAR\n",
    "VAR_INPUT\n"
    "    // Start a homing procedure on the rising edge\n"
    "    bExecute: BOOL;\n"
    "    // Acknowledge: a rising edge clears a latched bError/nErrorID\n"
    "    bReset: BOOL;\n"
    "END_VAR\n",
)

# 2. Declare the reset edge detector.
rep(
    "    ftExec: F_TRIG;\n",
    "    ftExec: F_TRIG;\n    rtReset: R_TRIG;\n",
)

# 3. Replace the reset-on-execute logic with a latched fault cleared only by bReset.
rep(
    "rtExec(CLK:=bExecute);\nftExec(CLK:=bExecute);\n\n"
    "bError R= NOT bExecute;\nIF NOT bError THEN\n    nErrorID := 0;\nEND_IF\n",
    "rtExec(CLK:=bExecute);\nftExec(CLK:=bExecute);\nrtReset(CLK:=bReset);\n\n"
    "// The fault is latched: only an explicit acknowledge (rising edge on bReset) clears it.\n"
    "// Dropping bExecute must not dismiss a homing fault.\n"
    "IF rtReset.Q THEN\n    bError := FALSE;\n    nErrorID := 0;\nEND_IF\n",
)

# 4. Do not silently clear the latched fault (or restart) when a new homing command arrives.
rep(
    "            IF rtExec.Q THEN\n"
    "                nHomeStateMachine := NEXT_MOVE;\n"
    "                nMoves := 0;\n"
    "                bDone := FALSE;\n"
    "                bBusy := TRUE;\n"
    "                bError := FALSE;\n"
    "                nErrorID := 0;\n"
    "                bInterrupted := FALSE;\n",
    "            // A latched fault blocks a new homing command until it is acknowledged\n"
    "            IF rtExec.Q AND NOT bError THEN\n"
    "                nHomeStateMachine := NEXT_MOVE;\n"
    "                nMoves := 0;\n"
    "                bDone := FALSE;\n"
    "                bBusy := TRUE;\n"
    "                bInterrupted := FALSE;\n",
)

out = text.replace("\n", "\r\n") if crlf else text
open(path, "wb").write(out.encode("utf-8"))
print("ok, crlf=%s" % crlf)
