"""Load immutable Canada snapshot into separate typed DuckDB tables."""
from pathlib import Path
import csv
R=Path(__file__).resolve().parents[1]
D=R/'data/raw/external/canada_electricity'
TABLES={s:'canada_'+s for s in ('generation_monthly','flows_monthly','availability_panel','cross_table_generation_checks','seasonal_naive_backtest','backtest_metrics','column_descriptions')}
def load_canada(db):
    types={'string':'VARCHAR','numeric':'DOUBLE','integer':'BIGINT','boolean':'BOOLEAN'}
    dictionary=list(csv.DictReader((D/'column_descriptions.csv').open(encoding='utf-8')))
    db.execute('BEGIN TRANSACTION')
    try:
        for stem,table in TABLES.items():
            schema={r['column']:types[r['type']] for r in dictionary if r['file']==stem+'.csv'}
            if not schema: schema={k:'VARCHAR' for k in ('file','column','type','description')}
            db.execute(f'CREATE OR REPLACE TABLE {table} AS SELECT * FROM read_csv(?, columns=?, header=true, nullstr=\'\')',[str(D/(stem+'.csv')),schema])
        db.execute('COMMIT')
    except Exception:
        db.execute('ROLLBACK'); raise
if __name__=='__main__':
    import duckdb
    from validate_data import validate
    validate(); out=R/'data/databases';out.mkdir(exist_ok=True)
    with duckdb.connect(str(out/'energy.duckdb')) as db: load_canada(db)
    print('Canada tables loaded')
