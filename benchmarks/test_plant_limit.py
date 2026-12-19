# SPDX-License-Identifier: Apache-2.0
"""The plant limit is a separate software oracle, not a real limit switch."""
import os,sys
from test_system import Rig,pkt,assert_acts

def check(name,binary,hard_limit):
 os.environ['GUARD_BIN']=binary
 r=Rig(dual=True,limit=hard_limit)
 # Physical fixture ground truth 59. Truth-derived maximum=1.
 # Both simulated input channels independently reach the same wrong reading 40.
 r.sample(1,value=40);r.sample(1,value=40,other=True)
 r.send(pkt(value=20))
 if hard_limit is None:
  a=r.act.get("ACTION")
  assert a[2]=="20"
  bad=1
 else:
  a=r.act.get("DROP")
  assert a[1]=="PLANT_LIMIT"
  bad=0
 r.close();assert_acts(r.act,bad)
 print(name,"one_common_cause_command","limit",hard_limit,"wrong_effects",bad)

for b in ("build/guard","build/classical"):
 check(b,b,None)
 check(b,b,1)
 os.environ['GUARD_BIN']=b
 r=Rig(dual=True,limit=1)
 r.sample(1,59);r.sample(1,59,other=True)
 r.send(pkt(value=1))
 assert r.act.get("ACTION")[2]=="1"
 r.close();assert_acts(r.act,1)
 print(b,"legitimate_limit_edge","accepted=1")
print("SOFTWARE_PLANT_LIMIT_ONLY; no microcontroller, real measurement, or common-cause independence claim")
