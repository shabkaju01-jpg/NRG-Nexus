from pathlib import Path
import json, hashlib, csv, calendar
R=Path(__file__).resolve().parents[1]
def validate():
 m=json.loads((R/'data/metadata/manifest.json').read_text()); ids={x['document_id'] for x in m}; assert len(ids)==len(m)
 for x in m:
  p=(R/x['path']).resolve(); assert p.is_relative_to(R); assert hashlib.sha256(p.read_bytes()).hexdigest()==x['sha256'],p
 q=json.loads((R/'data/evaluation/golden_questions.json').read_text()); assert len(q)==len({x['id'] for x in q})==len({x['question'] for x in q})==100
 assert all(set(x['relevant_document_ids'])<=ids for x in q)
 with (R/'data/raw/synthetic/monthly_generation.csv').open() as f: rows=list(csv.DictReader(f))
 assert len(rows)==len({(x['asset_id'],x['month']) for x in rows})==36
 for x in rows:
  y,m=map(int,x['month'].split('-')); assert 0<=float(x['generation_mwh'])<=float(x['capacity_mw'])*24*calendar.monthrange(y,m)[1]
 with (R/'data/raw/synthetic/equipment_maintenance_logs.csv').open() as f: rows=list(csv.DictReader(f))
 assert len(rows)==len({x['record_id'] for x in rows})==12
 assert all(x['asset_id'] in ids and x['status'] in ('open','closed') and float(x['downtime_hours'])>=0 for x in rows)
 from validate_canada import validate_canada
 validate_canada()
 print('PASS: manifest hashes, 100 unique questions, references, 36 generation rows, 12 maintenance rows')
if __name__=='__main__': validate()
