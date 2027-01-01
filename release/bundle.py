#!/usr/bin/env python3
"""Bind trusted same-run artifact to exact source/attempt, content and bounded paths."""
import argparse,hashlib,json,os,pathlib,re
p=argparse.ArgumentParser()
p.add_argument("mode",choices=["create","verify"]);p.add_argument("stage",choices=["unsigned","signed"]);p.add_argument("directory")
a=p.parse_args();d=pathlib.Path(a.directory)
source=os.environ["SOURCE"];run=os.environ["GITHUB_RUN_ID"];attempt=os.environ["GITHUB_RUN_ATTEMPT"]
assert re.fullmatch("[0-9a-f]{40}",source) and run.isdigit() and attempt.isdigit()
assert d.is_dir() and not d.is_symlink()
candidate=a.stage+".apk"; names=sorted(x.name for x in d.iterdir() if x.name!="manifest.json")
assert set(names) in ({candidate,"plan.json"},{candidate,"previous.apk","plan.json"})
def unique(pairs):
 out={}
 for k,v in pairs:
  if k in out: raise ValueError("Duplicate JSON key")
  out[k]=v
 return out
def decode(f):
 assert f.is_file() and not f.is_symlink() and f.stat().st_size<=65536
 return json.loads(f.read_text(),object_pairs_hook=unique)
plan=decode(d/"plan.json")
assert set(plan)=={"schema","source","version","version_code","certificate","previous_sha256","releases","refs","lineage"}
assert isinstance(plan["version"],str) and re.fullmatch(r"(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)",plan["version"])
assert isinstance(plan["certificate"],str) and re.fullmatch("[0-9a-f]{64}",plan["certificate"])
assert all(type(plan[k]) is list and all(type(x) is str for x in plan[k]) for k in ("releases","refs"))
assert type(plan["lineage"]) is list and all(type(x) is list and len(x)==4 and all(type(v) is str for v in x) for x in plan["lineage"])
assert type(plan["schema"]) is int and plan["schema"]==1 and plan["source"]==source
assert type(plan["version_code"]) is int and 0<plan["version_code"]<=2100000000
previous=plan["previous_sha256"]
assert previous is None or isinstance(previous,str) and re.fullmatch("[0-9a-f]{64}",previous)
assert ("previous.apk" in names)==(previous is not None)

hashes={}
for n in names:
 f=d/n;assert f.is_file() and not f.is_symlink() and 0<f.stat().st_size<=50*1024*1024
 hashes[n]=hashlib.sha256(f.read_bytes()).hexdigest()
if previous is not None:assert hashes["previous.apk"]==previous
m=dict(schema=1,source=source,run=run,attempt=attempt,stage=a.stage,sha256=hashes)
f=d/"manifest.json"
if a.mode=="create":
 with f.open("x") as fd:json.dump(m,fd,sort_keys=True);fd.write("\n")
else:
 assert f.is_file() and not f.is_symlink() and f.stat().st_size<4096
 actual=decode(f)
 assert type(actual["schema"]) is int and actual==m
print("Exact",a.stage,"artifact provenance and hashes verified")
