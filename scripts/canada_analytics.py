"""Bounded read-only analytics; no arbitrary SQL accepted."""
import re
from pathlib import Path
METRICS={'generation_mwh','receipts_mwh','deliveries_mwh','availability_mwh'}
def aggregate(db_path, geography, start, end, metric):
    import duckdb
    if metric not in METRICS: raise ValueError('Unsupported metric')
    if not all(re.fullmatch(r'\d{4}-(0[1-9]|1[0-2])',v) for v in (start,end)) or start>end: raise ValueError('Invalid period')
    if start<'2008-01' or end>'2026-08': raise ValueError('Outside snapshot coverage')
    y,m=map(int,start.split('-')); yy,mm=map(int,end.split('-')); expected=(yy-y)*12+mm-m+1
    with duckdb.connect(str(Path(db_path)),read_only=True) as db:
        total,n,observed=db.execute(f'SELECT sum({metric}), count(*), count({metric}) FROM canada_availability_panel WHERE geography=? AND month BETWEEN ? AND ?',[geography,start,end]).fetchone()
    return {'value':total if n==observed==expected else None,'observed_months':observed,'expected_months':expected,'unit':'MWh','geography':geography,'start':start,'end':end,'metric':metric,'source_id':'CA_AVAILABILITY_PANEL','source_version':'PUBLIC_RELEASE_V1_2026-11-01','complete':n==observed==expected}
