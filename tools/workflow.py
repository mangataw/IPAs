"""Recompute in a fresh worktree on each push attempt."""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

from tools.config import ROOT, read
from tools.sync import OUTPUT, parser, run


def git(directory,*args,check=True):
    return subprocess.run(["git",*args],cwd=directory,check=check,
                          capture_output=True,text=True,encoding="utf8")


def collect(directory,env):
    flags = []
    if env.get("SYNC_FORCE") == "true":
        flags.append("--force")
    if env.get("SYNC_APP"):
        flags.extend(("--app",env["SYNC_APP"]))
    if env.get("SYNC_PREVIEW") == "true":
        flags.append("--dry-run")
    tasks = [flags]
    if env.get("SYNC_OFFLINE") == "true":
        tasks = [["--offline",*flags]]
    if env.get("SYNC_MODE") == "release":
        tasks.insert(0,["--tag",env["SYNC_TAG"],*flags])
    changed,errors = set(), []
    for task in tasks:
        paths,issues = run(parser().parse_args(["--root",str(directory),*task]))
        changed.update(paths)
        errors.extend(issues)
    publish = sorted(p for p in changed if OUTPUT.fullmatch(p) and not p.startswith("cache/"))
    print("Changes:",", ".join(publish) or "none")
    return publish,errors


def publish(root,env,build=collect):
    branch = read(root/"config/source.json")["branch"]
    git(root,"check-ref-format","--branch",branch)
    ref = "refs/heads/"+branch
    for _ in range(3):
        git(root,"fetch","origin",ref)
        base = git(root,"rev-parse","FETCH_HEAD").stdout.strip()
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)/"checkout"
            git(root,"worktree","add","--detach",str(work),base)
            try:
                paths,issues = build(work,env)
                if not paths or env.get("SYNC_PREVIEW") == "true":
                    return issues
                git(work,"add","--",*paths)
                if git(work,"diff","--cached","--quiet",check=False).returncode == 0:
                    return issues
                labels = []
                for path in paths:
                    if path.endswith("/versions.json"):
                        from tools.versions import installable
                        rows = installable(read(work/path))
                        labels.append(path.split("/")[1]+" "+(rows[0]["version"] if rows else "archived"))
                message = "sync: "+(", ".join(labels) or "rebuild sources")
                git(work,"-c","user.name=github-actions[bot]","-c",
                    "user.email=41898282+github-actions[bot]@users.noreply.github.com","commit","-m",message)
                result = git(work,"push","origin","HEAD:"+ref,check=False)
                if result.returncode == 0:
                    return issues
                git(root,"fetch","origin",ref)
                if git(root,"rev-parse","FETCH_HEAD").stdout.strip() == base:
                    raise RuntimeError("Push rejected; verify branch permissions")
            finally:
                git(root,"worktree","remove","--force",str(work))
    raise RuntimeError("Branch changed repeatedly; retry the workflow")


if __name__ == "__main__":
    if sys.argv[1:] == ["--check"]:
        paths,issues = run(parser().parse_args(["--offline","--dry-run"]))
        if paths or issues:
            raise SystemExit("Stale generated files: "+", ".join(paths+issues))
    else:
        issues = publish(ROOT,os.environ)
        if issues:
            raise SystemExit("\n".join(issues))
