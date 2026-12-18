import json
import os
from pathlib import Path
import shutil
import subprocess
src = Path(__file__).resolve().parents[1]
root = Path.cwd()
def put(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2) + "\n")
def git(*args):
    subprocess.run(["git", *args], cwd=root, check=True)
langs = ["en", "de", "es-MX", "el", "fr"]
registry = json.loads((src / "default/i18n/locales.json").read_text())
put(root / "default/i18n/locales.json", {code: registry[code] for code in langs})
put(root / "default/i18n/en/cli.json", {"proof.greeting": "Hello"})
put(root / "default/i18n/translation-manifest.json", {})
(root / "scripts").mkdir(exist_ok=True)
shutil.copy(src / "scripts/i18n-sync.py", root / "scripts")
shutil.copy(src / "default/i18n/plural.jq", root / "default/i18n")
git("init", "-q")
git("add", "default", "scripts")
git("-c", "user.name=CI fixture", "-c", "user.email=ci@example.invalid", "commit", "-qm", "Fixture")
bindir = Path(os.environ["RUNNER_TEMP"]) / "fake-bin"
bindir.mkdir(exist_ok=True)
muse = bindir / "muse"
muse.write_text("""#!/usr/bin/env python3
import json, sys
from pathlib import Path
prompt = Path(sys.argv[sys.argv.index("--prompt-file") + 1]).read_text()
if "(es-MX)." in prompt:
    sys.exit(1)
print(json.dumps({"cli:proof.greeting": "Salut"}))
""")
muse.chmod(0o755)
with open(os.environ["GITHUB_PATH"], "a") as out: print(bindir, file=out)
