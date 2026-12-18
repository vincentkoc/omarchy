import concurrent.futures
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time

base, proposed = [Path(arg).resolve() for arg in sys.argv[1:]]
def run(root, name, env=None):
    start=time.monotonic()
    p=subprocess.run(["bash", str(root / "test/shell.d" / name)],cwd=root,env={**os.environ,"OMARCHY_PATH":str(root),"PATH":str(root/"bin")+":"+os.environ["PATH"],**(env or {})},stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
    if p.returncode:
        print(p.stdout[-3500:],flush=True)
        raise Exception(f"{name} exited {p.returncode}")
    return time.monotonic()-start, sorted(line for line in p.stdout.splitlines() if line.startswith("ok -"))
def compare_restart():
    before=run(base,"restart-shell-test.sh")
    ts=time.monotonic()
    with concurrent.futures.ThreadPoolExecutor(2) as pool:
        after=list(pool.map(lambda name: run(proposed,name),["restart-shell-test.sh","restart-shell-display-test.sh"]))
    elapsed=time.monotonic()-ts
    assert before[1]==sorted(after[0][1]+after[1][1])
    print(f"Restart tests: {before[0]:.2f}s sequential, {elapsed:.2f}s parallel, {len(before[1])} identical passing checks",flush=True)
def compare_runner():
    with tempfile.TemporaryDirectory() as temp:
        root=Path(temp)
        test=root/"test";cases=test/"shell.d"; cases.mkdir(parents=True)
        (cases/"base-test.sh").touch()
        for n in range(337): (cases/f"fixture-{n:03}-test.sh").write_text(f"echo 'ok - fixture {n}'\n")
        shims=root/"shims";shims.mkdir()
        countfile=root/"calls"
        for name in ("basename","cat"):
            shim=shims/name
            pattern="*-test.sh" if name=="basename" else "*.code"
            shim.write_text(f'#!/bin/bash\ncase "$1" in {pattern}) echo {name} >> "$COUNTER" ;; esac\nexec /usr/bin/{name} "$@"\n')
            shim.chmod(0o755)
        groups=[["--group=noncomp","--shard=1/2"],["--group=noncomp","--shard=2/2"],["--group=comp"],["--group=exclusive"]]
        counts=[];outcomes=[]
        for version in (base,proposed):
            for name in ["shell","headless"]: shutil.copy2(version/"test"/name,test/name)
            countfile.write_text("")
            assertions=[]
            for group in groups:
                p=subprocess.run(["bash",str(test/"shell"),*group],env={**os.environ,"PATH":str(shims)+":"+os.environ["PATH"],"COUNTER":str(countfile)},capture_output=True,text=True,check=True)
                assertions += [l for l in p.stdout.splitlines() if l.startswith("ok - fixture ")]
            counts.append(len(countfile.read_text().splitlines()));outcomes.append(sorted(assertions))
        assert outcomes[0]==outcomes[1] and len(outcomes[0])==337 and counts[0]>0 and counts[1]==0, counts
        print(f"Shell runner: {counts[0]} -> {counts[1]} external basename/result-code reads, same 337 files across four shards",flush=True)
def compare_collectors():
    with tempfile.TemporaryDirectory() as temp:
        p=Path(temp);shim=p/"timeout";counter=p/"counter"
        shim.write_text('#!/bin/bash\ncase "$(/usr/bin/readlink /proc/$$/fd/1)" in */codex-routes-forced/*.json) echo run >> "'+str(counter)+'";; esac\nexec /usr/bin/timeout "$@"\n')
        shim.chmod(0o755)
        results=[];names=[]
        for checkout in (base,proposed):
            counter.write_text("")
            el,checks=run(checkout,"agent-usage-partition-test.sh",{"PATH":str(p)+":"+str(checkout/"bin")+":"+os.environ["PATH"]})
            results.append(len(counter.read_text().splitlines()));names.append(checks)
        assert names[0]==names[1] and results == [23,7], (results, names)
        print(f"Forced reread: {results[0]} -> {results[1]} collector processes, {len(names[0])} passing checks in both runs",flush=True)
def preview():
    for v in (base,proposed):
        el,checks=run(v,"test-runner-test.sh")
        print(f"Test runner regression checks: {v.name} {len(checks)} passed in {el:.2f}s; live-preview check present: {any('previews each completed failure' in x for x in checks)}",flush=True)
tasks={"runner":compare_runner,"restart":compare_restart,"collectors":compare_collectors,"preview":preview}
for name in os.environ.get("PROOF_CASES",",".join(tasks)).split(","):
    print("Measuring",name,flush=True);tasks[name]()

