from pathlib import Path
import shutil
r=Path(__file__).resolve().parents[1]
for p in (r/'engineering/skills').glob('*/SKILL.md'):
 for base in ['.kiro/skills','.agents/skills']:
  dest=r/base/p.parent.name/p.name;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(p,dest)
