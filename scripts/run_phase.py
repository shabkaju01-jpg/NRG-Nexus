"""Kiro-owned controller. No shell interpolation or automatic merge."""
import argparse,json,shutil,subprocess,sys
from pathlib import Path
R=Path(__file__).resolve().parents[1]
def read(p): return json.loads((R/p).read_text(encoding='utf-8'))
def write(p,v):
 p=R/p;p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(v,indent=2),encoding='utf-8')
def run(args): return subprocess.run(args,cwd=R,check=True,text=True)
def output(args): return subprocess.check_output(args,cwd=R,text=True).strip()
def verify(p):
 import jsonschema
 d=read(f'.state/{p}/codex-to-kiro.json');jsonschema.validate(d,read('engineering/schemas/codex-to-kiro.json'))
 if d['phase']!=p or d['status']!='passed' or d['blockers'] or any(x['exit_code'] for x in d['checks']): raise SystemExit('Blocked implementation report')
 checks=read('config/phase_registry.json')[p]['checks']
 if not checks or not {c['id'] for c in checks} <= {c['id'] for c in d['checks']}: raise SystemExit('Missing acceptance evidence')
 for c in checks: run(c['argv'])
 run([sys.executable,'scripts/quality_gate.py'])
def main():
 a=argparse.ArgumentParser();a.add_argument('action',choices=['prepare','invoke','verify','deliver','ci']);a.add_argument('phase');a.add_argument('--stage',nargs='+');x=a.parse_args();p=x.phase;v=read('config/phase_registry.json')[p];branch=f'feat/phase-{p}-{v["name"]}';state=f'.state/{p}'
 if x.action=='prepare':
  if output(['git','status','--porcelain']): raise SystemExit('Dirty worktree; preserve existing changes')
  run(['git','fetch','origin','develop'])
  for dep in v['depends_on']:
   status=json.loads(output(['git','show','origin/develop:docs/PHASE_STATUS.json']))
   if status.get(dep)!='delivered': raise SystemExit('Dependency not integrated')
  run(['git','switch','-c',branch,'origin/develop']);write(f'{state}/kiro-to-codex.json',{'phase':p,'spec':v['spec'],'skills':v['skills'],'scope':[v['name']]})
 elif output(['git','branch','--show-current'])!=branch: raise SystemExit('Wrong phase branch')
 elif x.action=='invoke':
  if not (R/f'{state}/kiro-to-codex.json').exists(): raise SystemExit('Missing handoff')
  prompt=(R/'prompts/codex/master.md').read_text()+f'\nRead {state}/kiro-to-codex.json. Write {state}/codex-to-kiro.json. Use selected skills. Refined specs must exist; stop if draft. Do not commit.'
  add=R/f'{state}/codex-addendum.md'
  if add.is_file(): prompt+='\n\nKiro addendum:\n'+add.read_text(encoding='utf-8')
  codex_bin=shutil.which('codex.cmd') or shutil.which('codex') or 'codex.cmd'
  run([codex_bin,'exec','--sandbox','workspace-write',prompt])
 elif x.action=='verify': verify(p)
 elif x.action=='deliver':
  verify(p)
  if not x.stage: raise SystemExit('Explicit --stage paths required')
  if output(['git','diff','--cached','--name-only']): raise SystemExit('Existing staged changes')
  for path in x.stage:
   q=(R/path).resolve()
   if not q.is_relative_to(R) or q==R or q.is_dir() or not q.is_file() or path.startswith('-'): raise SystemExit('Stage individual files only')
  status=read('docs/PHASE_STATUS.json');status[p]='delivered';write('docs/PHASE_STATUS.json',status)
  run(['git','add','--',*x.stage,'docs/PHASE_STATUS.json']);run([sys.executable,'scripts/check_before_push.py']);run(['git','commit','-m',f'feat(phase-{p}): {v["name"]}']);run(['git','push','-u','origin',branch]);run(['gh','pr','create','--base','develop','--head',branch,'--title',f'Phase {p}: {v["name"]}','--body-file',f'docs/handoffs/phase-{p}.md'])
 elif x.action=='ci': run(['gh','pr','checks',branch,'--watch','--fail-fast'])
if __name__=='__main__': main()
