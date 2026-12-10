"""Hybrid local search: semantic similarity is primary; filename and exact terms refine it."""
import re, struct
import numpy as np
from .embeddings import EmbeddingModel


class SearchEngine:
    def __init__(self, database, embeddings: EmbeddingModel): self.db,self.embeddings=database,embeddings

    @staticmethod
    def _excerpt(text, query, limit=260):
        words=[w.lower() for w in re.findall(r"[\w-]+",query) if len(w)>2]
        lower=text.lower(); positions=[lower.find(w) for w in words if lower.find(w)>=0]
        start=max(0,(min(positions)-80) if positions else 0); excerpt=text[start:start+limit].strip()
        return ("…" if start else "")+excerpt+("…" if start+limit<len(text) else "")

    def search(self,user_id,query,extension=None,limit=100):
        query=query.strip()
        if not query: return []
        rows=self.db.vector_rows(user_id)
        if extension and extension!="All types": rows=[r for r in rows if r['extension']==extension]
        if not rows: return []
        q=self.embeddings.encode([query])[0]
        per_doc={}
        terms=set(w.lower() for w in re.findall(r"[\w-]+",query) if len(w)>2)
        for row in rows:
            vec=np.frombuffer(row['embedding'],dtype=np.float32)
            if len(vec)!=len(q): continue
            semantic=float(np.dot(q,vec)/(max(np.linalg.norm(q)*np.linalg.norm(vec),1e-9)))
            semantic=max(0.0,min(1.0,semantic))
            name=row['filename'].lower()
            name_score=sum(1 for t in terms if t in name)/max(1,len(terms))
            body=row['chunk_text'].lower()
            body_score=sum(1 for t in terms if t in body)/max(1,len(terms))
            # Exact lexical signals only refine semantic similarity, never manufacture a result.
            score=min(1.0,semantic*.78+name_score*.16+body_score*.06)
            item={"document_id":row['document_id'],"filename":row['filename'],"full_path":row['full_path'],"extension":row['extension'],"file_size":row['file_size'],"modified_at":row['modified_at'],"score":score,"semantic_score":semantic,"chunk":row['chunk_text'],"excerpt":self._excerpt(row['chunk_text'],query)}
            if row['document_id'] not in per_doc or score>per_doc[row['document_id']]['score']: per_doc[row['document_id']]=item
        return sorted(per_doc.values(),key=lambda x:x['score'],reverse=True)[:limit]
