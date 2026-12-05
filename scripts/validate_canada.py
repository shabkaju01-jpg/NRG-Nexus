"""Validate pinned release and independently recompute numeric evaluation labels."""
import csv,json,hashlib
from decimal import Decimal
from pathlib import Path
R=Path(__file__).resolve().parents[1]; D=R/'data/raw/external/canada_electricity'
def require(ok,msg):
    if not ok: raise ValueError(msg)
def read(name):
    with (D/name).open(encoding='utf-8',newline='') as f: return list(csv.DictReader(f))
def validate_canada():
    p=json.loads((D/'provenance.json').read_text())
    for name,h in p['files'].items(): require(hashlib.sha256((D/name).read_bytes()).hexdigest()==h,name+' checksum')
    for name,field,count,missing in [('generation_monthly.csv','generation_mwh',76776,18069),('flows_monthly.csv','flow_mwh',37888,12583)]:
        rows=read(name); require(len(rows)==count and sum(not r[field] for r in rows)==missing,name+' counts')
    rows=read('availability_panel.csv'); require(len(rows)==len({(r['month'],r['geography']) for r in rows})==3136,'panel keys')
    require(min(r['month'] for r in rows)=='2008-01' and max(r['month'] for r in rows)=='2026-08','period')
    require(len({r['geography'] for r in rows})==14,'geographies')
    checks=read('cross_table_generation_checks.csv'); require(len(checks)==3136 and all(Decimal(r['difference_mwh'])==0 for r in checks),'reconciliation')
    qs=json.loads((R/'data/evaluation/canada_questions.json').read_text()); ids={r['document_id'] for r in json.loads((R/'data/metadata/manifest.json').read_text())}
    require(len(qs)==len({q['id'] for q in qs})==len({q['question'] for q in qs})==100,'questions')
    for q in qs:
        require(set(q['relevant_document_ids'])<=ids,'references')
        if q['category']=='analytics':
            f=q['filters']; vals=[r[q['metric']] for r in rows if r['geography']==f['geography'] and f['start']<=r['month']<=f['end']]
            require(bool(vals) and all(vals) and sum(map(Decimal,vals))==Decimal(q['expected_answer']),q['id'])
    print('PASS: Canada checksums, row counts, null counts, panel keys, reconciliation, 100 questions and 86 numeric labels')
if __name__=='__main__': validate_canada()
