import sys

path = "lcls-twincat-motion/Library/POUs/Motion/FB_MotionHoming.TcPOU"
raw = open(path, "rb").read()
crlf = b"\r\n" in raw
text = raw.replace(b"\r\n", b"\n").decode("utf-8")

old = (
    "        FINAL_SETPOS:\n"
    "            fbSetPos(\n"
    "                Axis:=stMotionStage.Axis,\n"
    "                Execute:=TRUE,\n"
    "                Position:=stMotionStage.fHomePosition);\n"
    "            nHomeStateMachine := IDLE;\n"
    "            bBusy := FALSE;\n"
    "            bDone := TRUE;\n"
)
new = (
    "        FINAL_SETPOS:\n"
    "            IF bError THEN\n"
    "                // The fault is latched: a failed homing must not be reported as done and must\n"
    "                // not overwrite the axis position with the configured home position. Only the\n"
    "                // bReset acknowledge clears bError, after which a new homing can be started.\n"
    "                bBusy := FALSE;\n"
    "                bDone := FALSE;\n"
    "            ELSE\n"
    "                fbSetPos(\n"
    "                    Axis:=stMotionStage.Axis,\n"
    "                    Execute:=TRUE,\n"
    "                    Position:=stMotionStage.fHomePosition);\n"
    "                bBusy := FALSE;\n"
    "                bDone := TRUE;\n"
    "            END_IF\n"
    "            nHomeStateMachine := IDLE;\n"
)

n = text.count(old)
if n != 1:
    sys.exit("expected 1 match, found %d" % n)
text = text.replace(old, new)

out = text.replace("\n", "\r\n") if crlf else text
data = out.encode("utf-8")
if not data.startswith(b"\xef\xbb\xbf") and raw.startswith(b"\xef\xbb\xbf"):
    data = b"\xef\xbb\xbf" + data
open(path, "wb").write(data)
print("ok")
