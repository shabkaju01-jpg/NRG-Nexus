from pathlib import Path
import ast,json
import yaml,jsonschema
r=Path(__file__).resolve().parents[1]
def require(v,msg):
 if not v: raise ValueError(msg)
for p in r.rglob('*.json'): json.loads(p.read_text(encoding='utf-8'))
for p in r.rglob('*.py'):
 if any(part in {'.venv', 'venv', '__pycache__'} for part in p.parts): continue
 ast.parse(p.read_text(encoding='utf-8'),filename=str(p))
for p in r.rglob('*.yml'): yaml.safe_load(p.read_text(encoding='utf-8'))
for p in (r/'engineering/schemas').glob('*.json'): jsonschema.Draft202012Validator.check_schema(json.loads(p.read_text()))
for folder,count in [('.kiro/steering',25),('engineering/skills',38),('engineering/hooks',15)]:
 pattern='*/SKILL.md' if count==38 else '*.json' if count==15 else '*.md';require(len(list((r/folder).glob(pattern)))==count,folder)
for p in (r/'engineering/skills').glob('*/SKILL.md'):
 meta=yaml.safe_load(p.read_text().split('---')[1]);require(meta['name']==p.parent.name,'skill name')
 for base in ['.kiro/skills','.agents/skills']: require((r/base/p.parent.name/p.name).read_bytes()==p.read_bytes(),'skill drift')
for p in (r/'.kiro/steering').glob('*.md'): yaml.safe_load(p.read_text().split('---')[1])
reg=json.loads((r/'config/phase_registry.json').read_text());require(len(reg)==14,'phase count')
for k,v in reg.items():
 for f in ['requirements.md','design.md','tasks.md']: require((r/v['spec']/f).is_file(),f)
 for s in v['skills']: require((r/'engineering/skills'/s/'SKILL.md').is_file(),s)
 for d in v['depends_on']: require(d in reg and d<k,'dependency')
print('PASS: JSON, Python syntax, YAML, schemas, 25 steering, 38 synchronized skills, 15 events, 14 spec foundations')
