import subprocess,re
paths=subprocess.check_output(['git','diff','--cached','--name-only','-z']).decode().split('\0')
for p in filter(None,paths):
 if p.startswith(('data/raw/','data/evaluation/','data/metadata/','.state/')) or p.endswith(('.pem','.key')) or p.split('/')[-1]=='.env': raise SystemExit('Forbidden staged path: '+p)
diff=subprocess.check_output(['git','diff','--cached','--no-ext-diff'],text=True,encoding='utf-8',errors='replace')
if re.search(r'(?i)(-----BEGIN [A-Z ]*PRIVATE KEY-----|ghp_[a-z0-9]{30,}|sk-[a-z0-9_-]{30,})',diff): raise SystemExit('Potential secret')
subprocess.run(['git','diff','--cached','--check'],check=True)
