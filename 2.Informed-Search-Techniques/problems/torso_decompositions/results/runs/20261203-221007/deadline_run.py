import datetime,json,pathlib,subprocess,sys,time
from zoneinfo import ZoneInfo
cwd=pathlib.Path("/home/fndr/Desktop/AI/Project-AI/2.Informed-Search-Techniques")
results=cwd/"problems/torso_decompositions/results"
run=pathlib.Path(__file__).parent
zone=ZoneInfo("Europe/Tirane")
now=datetime.datetime.now(zone)
cutoff=now.replace(hour=23,minute=55,second=0,microsecond=0).timestamp()
status={"deadline":datetime.datetime.fromtimestamp(cutoff,zone).isoformat(),"minutes_per_graph":33,"graphs":{}}
def save():
 (run/"status.json").write_text(json.dumps(status,indent=2))
save()
for name in ["hard","medium","easy"]:
 remaining=cutoff-time.time()
 if remaining<=120:
  status["graphs"][name]={"state":"skipped due to deadline"};save();continue
 minutes=min(33,(remaining-90)/60)
 cmd=["/home/fndr/Desktop/AI/Project-AI/.venv/bin/python","-u","problems/torso_decompositions/train.py",name,"--gpu","--minutes",str(minutes),"--targets","40","--sa","24","--hc","8","--sample","32","--workers","4","--seed","20261203"]
 with (run/(name+".deadline.log")).open("ab",buffering=0) as log:
  p=subprocess.Popen(cmd,cwd=cwd,stdout=log,stderr=subprocess.STDOUT)
  status["graphs"][name]={"state":"running","pid":p.pid,"minutes":minutes};save()
  try:code=p.wait(timeout=max(1,cutoff-time.time()))
  except subprocess.TimeoutExpired:
   p.terminate()
   try:p.wait(timeout=5)
   except subprocess.TimeoutExpired:p.kill();p.wait()
   code=-1
 status["graphs"][name].update(state="finished" if code==0 else "failed",returncode=code);save()
sys.path.insert(0,str(cwd))
from problems.torso_decompositions import torso_decompositions as td
for name in ["hard","medium","easy"]:
 try:
  state=json.loads((results/(name+".json")).read_text())
  sub=json.loads((results/(name+".submission.json")).read_text())
  g=td.Graph.read(str(results.parent/"data"/(name+".gr")))
  vectors=sub[0]["decisionVector"];assert len(vectors)<=20
  pts=[]
  for v in vectors:
   assert sorted(v[:-1])==list(range(g.n)) and 0<=v[-1]<g.n
   pts.append((v[-1],td.width_curve(td.outdegrees(g,v[:-1]))[v[-1]]))
  hv=td.hypervolume(pts,(g.n,g.n));assert hv==state["hv20"]
  status["graphs"].setdefault(name,{}).update(verified=True,hv20=hv)
 except Exception as exc:status["graphs"].setdefault(name,{}).update(verified=False,error=str(exc))
 save()
status["finished_at"]=datetime.datetime.now(zone).isoformat();save()
