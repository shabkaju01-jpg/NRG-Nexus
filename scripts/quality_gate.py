import subprocess,sys
from pathlib import Path
r=Path(__file__).resolve().parents[1]
for cmd in [[sys.executable,'scripts/validate_starter.py'],['git','diff','--check'],[sys.executable,'-m','pytest','tests','-q','-m','not local_dataset'],[sys.executable,'-m','ruff','check','src','tests'],[sys.executable,'-m','mypy','src'],[sys.executable,'-m','pip_audit','--requirement','requirements-dev.txt']]:
 subprocess.run(cmd,cwd=r,check=True)
