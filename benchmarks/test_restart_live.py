# SPDX-License-Identifier: Apache-2.0
"""Stop three processes after observing the simulated effect; new process set shares durable claims."""
from pathlib import Path
from tempfile import TemporaryDirectory
import os
from test_system import Rig,pkt,assert_acts

for exe in ("build/guard","build/classical"):
 os.environ["GUARD_BIN"]=exe
 with TemporaryDirectory() as d:
  r=Rig(ledger=d)
  r.sample();r.send(pkt())
  assert r.act.get("ACTION")[1:3]==["1","20"]
  r.guard.kill()
  r.act.get("REST")
  r.close(killed=True)
  assert_acts(r.act,1)
  assert (Path(d)/"0000000001.intent").stat().st_size==4
  print(exe,"first_effect_observed_then_stop")
  r=Rig(ledger=d) # same fixed epoch and persistent claims
  # No effect unless explicitly asked. State is not deemed DONE from intent.
  assert_acts(r.act,0)
  r.sample();r.send(pkt())
  assert r.act.get("DROP")[1:3]==["INTENT_CLAIMED_OR_STORAGE_FAILED","1"]
  r.sample(id=2);r.send(pkt(seq=2,sample=2,value=20))
  assert r.act.get("ACTION")[1:3]==["2","20"]
  r.close();assert_acts(r.act,1)
  print(exe,"new_process_set_old_id_refused_new_id_accepted")
print("LIVE_RESTART_PASS 2 arms; fixed epoch, host fsync, no physical cut; durable intent is not a receipt")
