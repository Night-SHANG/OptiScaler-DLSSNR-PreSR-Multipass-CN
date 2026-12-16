#!/usr/bin/env python3
from __future__ import annotations
import argparse, json, os, shutil, subprocess, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]

def run(*cmd,cwd=None): subprocess.run(list(cmd),cwd=cwd,check=True)

def main():
    ap=argparse.ArgumentParser(); ap.add_argument('--worktree',type=Path,default=ROOT/'_upstream'); ap.add_argument('--ref',default=''); ap.add_argument('--no-submodules',action='store_true'); args=ap.parse_args()
    cfg=json.loads((ROOT/'upstream.json').read_text())
    ref=args.ref or cfg.get('commit') or cfg.get('branch','master')
    if ref=='auto': ref=cfg.get('branch','master')
    if args.worktree.exists(): shutil.rmtree(args.worktree)
    run('git','init',str(args.worktree))
    run('git','remote','add','origin',cfg['repository'],cwd=args.worktree)
    run('git','fetch','--no-tags','--depth=1','origin',ref,cwd=args.worktree)
    run('git','checkout','--detach','FETCH_HEAD',cwd=args.worktree)
    if not args.no_submodules: run('git','submodule','update','--init','--recursive','--jobs=4','--depth=1',cwd=args.worktree)
    sha=subprocess.check_output(['git','rev-parse','HEAD'],cwd=args.worktree,text=True).strip()
    # MSBuild imports environment properties. Set the updater marker only
    # when the exact vetted release is checked out, not for development refs.
    from package_nr import SHA, TAG
    if sha == SHA and os.getenv('GITHUB_ENV'):
        with open(os.environ['GITHUB_ENV'], 'a', encoding='utf-8') as env:
            env.write(f'OptiScalerNrPackageTag={TAG}\n')
    print(sha)
if __name__=='__main__': main()
