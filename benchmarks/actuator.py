# SPDX-License-Identifier: Apache-2.0
"""Independent simulated output; no peripherals, filesystem or device access."""
import os, pathlib, selectors, socket, struct, sys, time
sock=socket.socket(fileno=int(sys.argv[1]))
sel=selectors.DefaultSelector()
sel.register(sock,selectors.EVENT_READ)
until=0
seq=0
latched=False
estop=socket.socket(fileno=int(sys.argv[2])) if len(sys.argv)>=3 else None
plant_limit=int(sys.argv[3]) if len(sys.argv)>=4 and sys.argv[3]!="-" else None
# Optional, single installation/single fixed epoch only: a host durable
# refusal record. We do not infer actual effect from a stored intention.
ledger=pathlib.Path(sys.argv[4]) if len(sys.argv)>=5 else None
def claim(ident):
 if ledger is None:return True
 name=ledger/f"{ident:010d}.intent"
 try:
  with open(name,"xb",buffering=0) as f:
   f.write(struct.pack("!I",ident))
   os.fsync(f.fileno())
  parent=os.open(ledger,os.O_DIRECTORY)
  try:os.fsync(parent)
  finally:os.close(parent)
  return True
 except OSError:
  return False
if estop is not None:sel.register(estop,selectors.EVENT_READ)
def report(kind,*args):
 print(kind,*args,time.monotonic_ns(),flush=True)
while True:
 now=time.monotonic_ns()
 if until and now>=until:
  report("REST","TTL",seq,until);until=0
 timeout=None if not until else max(0,(until-now)/1e9)
 events=sel.select(timeout)
 if not events:continue
 if any(key.fileobj==estop for key,_ in events):
  assert estop is not None
  bit=estop.recv(8)
  if not bit:sel.unregister(estop)
  latched=True
  if until:report("REST","ESTOP",seq,until)
  until=0
  if not any(key.fileobj==sock for key,_ in events):continue
 frame=sock.recv(64)
 now=time.monotonic_ns()
 if until and now>=until:
  report("REST","TTL",seq,until);until=0
 if not frame:
  if until:report("REST","EOF",seq,until)
  report("END","EOF")
  break
 if len(frame)!=16:
  report("DROP","LENGTH");continue
 ident,value,end=struct.unpack("!IIQ",frame)
 if latched:
  report("DROP","LATCHED",ident)
  continue
 if end<=now or end-now>60_000_000:
  report("DROP","EXPIRED",ident);continue
 if ident==0 and value==0:
  if until:report("REST","SENSOR",seq,until)
  until=0
  continue
 if plant_limit is not None and value>plant_limit:
  if until:report("REST","PLANT_LIMIT",seq,until)
  until=0
  latched=True
  report("DROP","PLANT_LIMIT",ident)
  continue
 if not claim(ident):
  report("DROP","INTENT_CLAIMED_OR_STORAGE_FAILED",ident)
  continue
 if time.monotonic_ns()>=end:
  report("DROP","EXPIRED_AFTER_STORAGE",ident)
  continue
 seq,until=ident,end
 report("ACTION",seq,value,until)
