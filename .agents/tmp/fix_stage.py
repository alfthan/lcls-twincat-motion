import sys

path = "lcls-twincat-motion/Library/POUs/Motion/FB_MotionStage.TcPOU"
raw = open(path, "rb").read()
crlf = b"\r\n" in raw
text = raw.replace(b"\r\n", b"\n").decode("utf-8")

old = (
    "// Some custom home handling\n"
    "fbMotionHome(\n"
    "    stMotionStage:=stMotionStage,\n"
    "    bExecute:=bExecHome);\n"
)
new = (
    "// Some custom home handling\n"
    "// bReset is the acknowledge for a latched homing fault: releasing bExecHome no\n"
    "// longer clears it. stMotionStage.bReset is still set here; the reset block near\n"
    "// the end of this program clears the flag later in the same scan.\n"
    "fbMotionHome(\n"
    "    stMotionStage:=stMotionStage,\n"
    "    bExecute:=bExecHome,\n"
    "    bReset:=stMotionStage.bReset);\n"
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
print("ok, crlf=%s, bom=%s" % (crlf, data[:3] == b"\xef\xbb\xbf"))
