import sys

path = "lcls-twincat-motion/Library/POUs/Motion/FB_MotionHoming.TcPOU"
raw = open(path, "rb").read()
text = raw.replace(b"\r\n", b"\n").decode("utf-8")

old = (
    "        Audit finding #1326 (2026-11-30): removed the reset-on-execute logic\n"
    "        (bError R= NOT bExecute) and added the bReset acknowledge input.\n"
)
new = (
    "        Audit finding #1326 (2026-11-30): the block used to clear bError whenever\n"
    "        bExecute was false; that reset-on-execute logic was removed and an explicit\n"
    "        bReset acknowledge input added, so the fault now stays latched.\n"
)

n = text.count(old)
if n != 1:
    sys.exit("expected 1 match, found %d" % n)
text = text.replace(old, new)

data = text.replace("\n", "\r\n").encode("utf-8")
if raw.startswith(b"\xef\xbb\xbf") and not data.startswith(b"\xef\xbb\xbf"):
    data = b"\xef\xbb\xbf" + data
open(path, "wb").write(data)
print("ok")
