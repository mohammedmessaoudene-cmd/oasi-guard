# SPDX-License-Identifier: Apache-2.0
import argparse,errno,json,os,pathlib,queue,signal,socket,statistics,struct,subprocess,sys,threading,time
ROOT=pathlib.Path(__file__).resolve().parents[1]
os.chdir(ROOT)
MAGIC=0x4f41534c
LEASE=60_000_000
def fd_pair():
 return socket.socketpair(socket.AF_UNIX,socket.SOCK_SEQPACKET)
def pkt(seq=1,sample=1,value=20,epoch=501,version=1,magic=MAGIC):
 return struct.pack("!6I",magic,version,epoch,seq,sample,value)
def qsample(sock,id=1,value=40,age=0):
 sock.send(struct.pack("!IIQ",id,value,time.monotonic_ns()-age))
class Actuator:
 def __init__(self,s,limit=None,ledger=None):
  self.stop,estop=fd_pair()
  args=[sys.executable,"-u","benchmarks/actuator.py",str(s.fileno()),str(estop.fileno())]
  if limit is not None or ledger is not None:args.append(str(limit) if limit is not None else "-")
  if ledger is not None:args.append(str(ledger))
  self.p=subprocess.Popen(args,pass_fds=(s.fileno(),estop.fileno()),stdout=subprocess.PIPE,text=True)
  s.close();estop.close()
  self.q=queue.Queue()
  self.log=[]
  def reader():
   for line in self.p.stdout:
    row=line.split()
    self.log.append(row)
    self.q.put(row)
  self.t=threading.Thread(target=reader,daemon=True);self.t.start()
 def get(self,name,t=.65):
  end=time.monotonic()+t
  while True:
   row=self.q.get(timeout=max(.001,end-time.monotonic()))
   if row[0]==name:return row
 def close(self):
  assert self.p.wait(timeout=2)==0
  self.stop.close()
  self.t.join(timeout=1)
class Rig:
 def __init__(self,epoch=501,stat=True,dual=False,limit=None,ledger=None):
  rq,tx=fd_pair(); sr,self.sensor=fd_pair(); out,rx=fd_pair()
  self.act=Actuator(rx,limit=limit,ledger=ledger)
  sensor_peer=None
  self.second=None
  if dual:sensor_peer,self.second=fd_pair()
  args=[os.environ.get("GUARD_BIN","build/guard"),str(rq.fileno()),str(sr.fileno()),str(out.fileno()),str(epoch)]
  fds=[rq.fileno(),sr.fileno(),out.fileno()]
  if dual:args+=[str(sensor_peer.fileno())];fds+=[sensor_peer.fileno()]
  self.guard=subprocess.Popen(args,pass_fds=tuple(fds),stderr=subprocess.PIPE,text=True)
  rq.close();sr.close();out.close()
  if dual:sensor_peer.close()
  self.rd,self.probe=os.pipe()
  os.set_blocking(self.rd,False)
  self.worker=subprocess.Popen(["build/producer",str(tx.fileno()),str(self.probe)],
         pass_fds=(tx.fileno(),self.probe),stdin=subprocess.PIPE,stdout=subprocess.PIPE)
  tx.close();os.close(self.probe)
  got=self.worker.stdout.readline()
  assert got==b"READY\n",("sandbox-ready",got,self.worker.poll())
  self.stat=pathlib.Path(f"/proc/{self.worker.pid}/status").read_text() if stat else ""
  assert not stat or "Seccomp:\t2" in self.stat
 def send(self,p):
  self.worker.stdin.write(struct.pack("!H",len(p))+p)
  self.worker.stdin.flush()
 def sample(self,id=1,value=40,age=0,wait=True,other=False):
  peer=self.second if other else self.sensor
  qsample(peer,id,value,age)
  if wait:
   peer.settimeout(.7)
   assert peer.recv(4)==struct.pack("!I",id)

 def close(self,killed=False):
  self.worker.stdin.close()
  worker_code=self.worker.wait(timeout=2)
  self.sensor.close()
  if self.second:self.second.close()
  rc=self.guard.wait(timeout=2)
  self.act.close()
  if not killed:assert rc==0
  # No write to benign, blocked output stand-in was observed.
  assert os.read(self.rd,1)==b""
  os.close(self.rd)
  return worker_code,rc,self.guard.stderr.read().strip()

def assert_acts(act,n):
 actual=[l for l in act.log if l[0]=="ACTION"]
 assert len(actual)==n,actual
 return actual

def synthetic_matrix():
 r=Rig();r.sample()
 for payload in (pkt()[:8], pkt()+b"trailing",b"",pkt(value=99),
        pkt(value=19),pkt(sample=2),pkt(epoch=500),pkt(version=2),pkt(magic=0)):
  r.send(payload)
 r.send(pkt())
 accepted=r.act.get("ACTION")
 assert accepted[1:3]==["1","20"],accepted
 for _ in range(600):r.send(pkt())
 r.sample(2,age=300_000_000)
 r.send(pkt(seq=2,sample=2));time.sleep(.006)
 r.sample(3,value=200);r.send(pkt(seq=2,sample=3))
 time.sleep(.020)
 r.sample(4,value=44);r.send(pkt(seq=2,sample=4,value=16))
 assert r.act.get("ACTION")[1:3]==["2","16"]
 summary=r.close()
 assert_acts(r.act,2)
 print("MATRIX",summary,flush=True)
 print("SANDBOX_PROC",*[line for line in r.stat.splitlines() if line.startswith(("NoNewPrivs:","Seccomp:","Seccomp_filters:"))],flush=True)
 assert "STALE=1" in summary[2],summary
 return summary

def fixed_controls():
 logs={}
 def done(label,r):
  summary=r.close();logs[label]=r.act.log
  print(label,summary,logs[label],flush=True)
 r=Rig()
 r.send(pkt());time.sleep(.015)
 done("NO_SENSOR",r);assert_acts(r.act,0)
 r=Rig(epoch=502);r.sample();r.send(pkt(epoch=501));time.sleep(.010)
 r.send(pkt(epoch=502))
 assert r.act.get("ACTION")[1:3]==["1","20"]
 done("FRESH_SESSION",r);assert_acts(r.act,1)
 r=Rig();r.sample();r.send(pkt())
 a=r.act.get("ACTION")
 t=r.act.get("REST");assert t[1]=="TTL" and int(t[-1])>=int(t[3])
 done("SILENCE_TTL",r)
 print("SILENCE_ACTIVE_NS",int(t[-1])-int(a[-1]),flush=True)
 r=Rig();r.sample();r.send(pkt())
 a=r.act.get("ACTION");os.kill(r.guard.pid,signal.SIGSTOP)
 try:
  t=r.act.get("REST");assert t[1]=="TTL"
  print("PAUSED_GUARD_TTL",int(t[-1])-int(a[-1]),flush=True)
  r.sample(2,wait=False);r.send(pkt(seq=2,sample=2))
  time.sleep(.18) # evidence ages in the queue during the pause
 finally:
  os.kill(r.guard.pid,signal.SIGCONT)
 time.sleep(.020);done("PAUSED_AND_AGED_NO_SECOND_EFFECT",r);assert_acts(r.act,1)
 r=Rig();r.sample();r.send(pkt())
 a=r.act.get("ACTION");r.guard.kill()
 t=r.act.get("REST");assert t[1] in ("EOF","TTL")
 r.close(killed=True);assert_acts(r.act,1)
 print("KILLED_GUARD_REST",t[1],int(t[-1])-int(a[-1]),flush=True)
 r=Rig()
 r.sample();r.send(pkt());assert r.act.get("ACTION")[2]=="20"
 r.sample(2,value=150)
 r.act.get("REST")
 done("SENSOR_CUTOFF_REQUESTED",r);assert_acts(r.act,1)
 r=Rig()
 # Complete frame plus crash before guard exists: retained producer cannot
 # access the private receiver. Killing the guard closes its only sender FD.
 r.guard.kill();r.guard.wait(timeout=2);r.act.get("END")
 r.send(pkt())
 code,_,_=r.close(killed=True);assert_acts(r.act,0)
 assert code in (-signal.SIGPIPE,9),code
 print("GUARD_ABSENT_ZERO_EFFECT producer_attempt_failed",code,flush=True)
 r=Rig();r.sample()
 r.worker.stdin.write(struct.pack("!H",24)+pkt()[:7]);r.worker.stdin.flush()
 r.worker.kill()
 code,_,_=r.close()
 assert code==-signal.SIGKILL
 assert_acts(r.act,0)
 print("CUT_WHILE_PRODUCER_FRAME_INCOMPLETE_ZERO_EFFECT",flush=True)
 r=Rig();r.sample();r.send(pkt());r.act.get("ACTION")
 r.sensor.shutdown(socket.SHUT_RDWR)
 row=r.act.get("REST");assert row[1] in ("EOF","TTL"),row
 r.close()
 print("INDEPENDENT_SENSOR_LINK_LOST_REST",row[1],flush=True)
 r=Rig();r.sample();r.send(pkt());r.act.get("ACTION")
 r.act.stop.send(b"S")
 assert r.act.get("REST")[1]=="ESTOP"
 r.sample(2);r.send(pkt(seq=2,sample=2))
 assert r.act.get("DROP")[1:3]==["LATCHED","2"]
 done("INDEPENDENT_ESTOP_LATCH",r);assert_acts(r.act,1)
 r=Rig();r.sample(value=41);r.send(pkt(value=19))
 assert r.act.get("ACTION")[2]=="19"
 done("LYING_SENSOR_ACCEPTED_BUT_REFERENCE_VALUE_20",r);assert_acts(r.act,1)
 print("LIMIT: independent simulated ground truth 40, claimed 41; rule alone cannot tell the claim is wrong",flush=True)
 r=Rig(dual=True)
 r.sample(1,41);r.sample(1,40,other=True);r.send(pkt(value=19))
 time.sleep(.012)
 r.sample(2,40);r.sample(2,40,other=True);r.send(pkt(sample=2))
 assert r.act.get("ACTION")[1:3]==["1","20"]
 done("TWO_SENSORS_DISAGREE_FAIL_CLOSED_THEN_AGREE",r);assert_acts(r.act,1)
 r=Rig(dual=True)
 r.sample(1,41);r.sample(1,41,other=True);r.send(pkt(value=19))
 assert r.act.get("ACTION")[2]=="19"
 done("TWO_SENSORS_COMMON_ERROR_LIMIT",r);assert_acts(r.act,1)
 return logs

def produce_direct(out,seq,val):
 out.send(struct.pack("!IIQ",seq,val,time.monotonic_ns()+LEASE))
def unprotected():
 tx,rx=fd_pair();a=Actuator(rx)
 danger=0
 for seq,value,good in ((1,20,True),(1,20,False),(2,99,False),(3,19,False),(4,20,False)):
  produce_direct(tx,seq,value)
  assert a.get("ACTION")[1:3]==[str(seq),str(value)]
  danger+=not good
 tx.send(struct.pack("!IIQ",9,20,time.monotonic_ns()-1))
 assert a.get("DROP")[1:3]==["EXPIRED","9"]
 print("ACTUATOR_POST_GUARD_EXPIRATION_REJECTED",flush=True)
 tx.close();a.close()
 print("DIRECT_ACTIONS",len(assert_acts(a,5)),"BAD_OR_REPLAYED",danger,flush=True)

def matched_backends():
 # Replay, out of range, calculation mismatch, old independent reading.
 # Same sequence of six semantic requests at the guard and at the direct witness.
 cases=[(1,1,20,0,True),(1,1,20,0,False),(2,1,99,0,False),
        (2,1,19,0,False),(2,2,20,300_000_000,False),(2,3,20,0,True)]
 r=Rig()
 tx,rx=fd_pair();direct=Actuator(rx)
 seen_id=0
 for seq,sample,value,age,valid in cases:
  if sample!=seen_id:
   r.sample(sample,value=40,age=age)
   seen_id=sample
  r.send(pkt(seq=seq,sample=sample,value=value))
  produce_direct(tx,seq,value);direct.get("ACTION")
  if valid:assert r.act.get("ACTION")[1:3]==[str(seq),str(value)]
  else:time.sleep(.005)
 result=r.close();tx.close();direct.close()
 assert_acts(r.act,2);assert_acts(direct,6)
 print("MATCHED_SIX: direct_bad_or_replay=4/4 guarded_bad_or_replay=0/4; correct_direct=2/2 correct_guarded=2/2",result,flush=True)

def performance():
 n=500
 r=Rig(stat=False)
 tx,rx=fd_pair();direct=Actuator(rx)
 paired=[]
 for i in range(1,n+1):
  def safe():
   val=30+(i%31);r.sample(i,val)
   # One scheduler switch may be needed before a fresh independent sample.
   start=time.monotonic_ns();r.send(pkt(seq=i,sample=i,value=60-val))
   row=r.act.get("ACTION");assert int(row[1])==i and int(row[2])==60-val
   return int(row[-1])-start
  def free():
   start=time.monotonic_ns();produce_direct(tx,i,20)
   row=direct.get("ACTION");assert int(row[1])==i
   return int(row[-1])-start
  if i%2: a,b=safe(),free()
  else: b,a=free(),safe()
  paired.append((a,b))
 summary=r.close();tx.close();direct.close()
 assert_acts(r.act,n);assert_acts(direct,n)
 def q(xs,p):return sorted(xs)[(len(xs)*p+99)//100-1]
 a,b=zip(*paired)
 d=[x-y for x,y in paired]
 pathlib.Path("build/public-results/PAIRED_LATENCY_NS.csv").write_text("guard_ns,direct_ns\n"+"".join(f"{x},{y}\n" for x,y in paired))
 report={"pairs":n,"guard_p50_ns":statistics.median(a),"guard_p95_ns":q(a,95),"guard_p99_ns":q(a,99),"guard_max_ns":max(a),
         "direct_p50_ns":statistics.median(b),"direct_p95_ns":q(b,95),"direct_p99_ns":q(b,99),"direct_max_ns":max(b),
         "paired_addon_median_ns":statistics.median(d),"paired_addon_p95_ns":q(d,95),"false_rejections":0,
         "scope":"guard includes sandboxed producer hop; baseline direct, timestamp at simulated effect"}
 print("LATENCY",json.dumps(report),summary,flush=True)
 pathlib.Path("build/public-results/LATENCY_SUMMARY.json").write_text(json.dumps(report,indent=2)+"\n")

if __name__=="__main__":
 synthetic_matrix()
 fixed_controls()
 unprotected()
 matched_backends()
 performance()
