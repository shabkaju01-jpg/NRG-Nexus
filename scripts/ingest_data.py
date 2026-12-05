"""Local baseline ingestion; rebuilds named PoC collection and tables only."""
from validate_data import R,validate
import json
import fitz
from docx import Document
import chromadb, duckdb
from ingest_canada import load_canada
from sentence_transformers import SentenceTransformer

def main():
 validate(); out=R/'data/databases';out.mkdir(exist_ok=True)
 model=SentenceTransformer('sentence-transformers/all-MiniLM-L6-v2',device='cpu'); tok=model.tokenizer
 client=chromadb.PersistentClient(path=str(out/'chroma')); col=client.get_or_create_collection('nrg_poc',metadata={'hnsw:space':'cosine'})
 db=duckdb.connect(str(out/'energy.duckdb')); load_canada(db); chunks=[]
 for x in json.loads((R/'data/metadata/manifest.json').read_text()):
  p=R/x['path']; id=x['document_id']
  if x['source_type']=='external_market' and p.suffix=='.csv': continue
  if p.suffix=='.csv':
   table={'GEN':'synthetic_generation','MAINT':'synthetic_maintenance'}[id]; db.execute(f'CREATE OR REPLACE TABLE {table} AS SELECT * FROM read_csv_auto(?)',[str(p)]);continue
  if p.suffix=='.pdf':
   with fitz.open(p) as doc: pages=[page.get_text(sort=True) for page in doc]
  elif p.suffix=='.docx': pages=['\n'.join(a.text for a in Document(p).paragraphs)]
  else: pages=[p.read_text(encoding='utf-8')]
  for page,text in enumerate(pages,1):
   tokens=tok.encode(text,add_special_tokens=False)
   for start in range(0,len(tokens),180):
    body=tok.decode(tokens[start:start+220]); meta={k:v for k,v in x.items() if v is not None};meta['page']=page if p.suffix=='.pdf' else 0
    chunks.append({'id':f'{id}:{page}:{start}','text':body,'metadata':meta})
 if chunks:
  col.upsert(ids=[c['id'] for c in chunks],documents=[c['text'] for c in chunks],metadatas=[c['metadata'] for c in chunks],embeddings=model.encode([c['text'] for c in chunks],normalize_embeddings=True,batch_size=8).tolist())
  stale=set(col.get()['ids'])-{c['id'] for c in chunks}
  if stale: col.delete(ids=sorted(stale))
 (out/'chunks.jsonl').write_text('\n'.join(json.dumps(c) for c in chunks),encoding='utf-8');db.close();print(f'Indexed {len(chunks)} chunks; CSV tables loaded')
if __name__=='__main__': main()
