"""Download to KaggleHub cache; do not redistribute or ingest automatically."""
import argparse,json,hashlib
from pathlib import Path
from validate_data import R
p=argparse.ArgumentParser();p.add_argument('--license-reviewed',required=True,help='Record verified license and permitted use before downloading');a=p.parse_args()
import kagglehub
slug='hgultekin/canada-monthly-electricity-benchmark'; root=Path(kagglehub.dataset_download(slug)); files=[]
for f in sorted(root.rglob('*')):
 if f.is_file(): files.append({'path':str(f.relative_to(root)),'bytes':f.stat().st_size,'sha256':hashlib.sha256(f.read_bytes()).hexdigest()})
record={'source_url':'https://www.kaggle.com/datasets/'+slug,'cache_path':str(root),'license_review_user_supplied':a.license_reviewed,'files':files,'status':'downloaded_pending_schema_review'}
(R/'data/metadata/canada_download.json').write_text(json.dumps(record,indent=2));print(root)
