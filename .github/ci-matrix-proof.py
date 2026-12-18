import json, os, subprocess, sys, tempfile, textwrap
from pathlib import Path
base, proposed = [Path(arg).resolve() for arg in sys.argv[1:]]
def invoke(source, jobs, extract):
    wf = (source / ".github/workflows/i18n-sync.yml").read_text()
    script = textwrap.dedent(wf.split("python3 - <<'PY'\n", 1)[1].split("\n          PY", 1)[0])
    with tempfile.TemporaryDirectory() as tmp:
        d = Path(tmp)
        (d / "pending.json").write_text(json.dumps({"locales": sorted(jobs), "jobs": jobs}))
        (d / "scan.json").write_text(json.dumps({"candidates": extract, "menuCatalogStale": False}))
        out = d / "out"
        subprocess.run([sys.executable, "-c", script], check=True, cwd=source,
                       env={**os.environ, "RUNNER_TEMP": tmp, "GITHUB_OUTPUT": str(out)})
        return dict(line.split("=",1) for line in out.read_text().splitlines())
codes = sorted(set(json.loads((proposed / "default/i18n/locales.json").read_text())) - {"en"})
def job(keys):
    return {"pending": keys, "prune": [], "count": len(keys)}
for keys in [1, 5, 6, "manual", "unknown", "extract", "prune", "empty"]:
    units = ["cli:key" + str(i) for i in range(keys)] if isinstance(keys, int) else ["manual:chapter.md"]
    jobs = {code: job(units) for code in codes}
    if keys == "unknown": jobs = {code: job(["other:entry"]) for code in codes}
    if keys == "extract" or keys == "empty": jobs = {}
    if keys == "prune": jobs = {code: {"pending": [], "prune":["shell:retired"], "count":1} for code in codes}
    a,b = (invoke(source,jobs,keys=="extract") for source in [base,proposed])
    for field in ["locales","has_work","extract"]: assert a[field] == b[field], field
    selected = json.loads(a["locales"])
    groups = json.loads(b["matrix"])["include"]
    assert sorted(code for g in groups for code in g["locales"]) == sorted(selected)
    assert all(g["minutes"] == 45*len(g["locales"]) for g in groups)
    expected = (len(selected)+3)//4 if keys in [1,5,"prune"] else len(selected)
    assert len(groups) == expected
    print(f"{keys}: {len(selected)} -> {len(groups)} runners, same {len(selected)} locales")
