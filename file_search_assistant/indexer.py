"""Recursive, read-only indexer designed to run in a worker thread."""
from pathlib import Path
import hashlib
from datetime import datetime
from .config import SUPPORTED_EXTENSIONS
from .readers import DocumentReader, normalize_text
from .chunker import TextChunker


class Indexer:
    def __init__(self,db,embeddings,chunk_size=400,overlap=80):
        self.db,self.embeddings=db,embeddings; self.reader=DocumentReader(); self.chunker=TextChunker(chunk_size,overlap)

    def index(self,user_id,folders,progress=lambda **kw:None,remove_missing=False):
        paths=[]; unsupported=0; invalid_roots=[]
        for folder in folders:
            root=Path(folder).expanduser()
            if root.is_file() and root.suffix.lower() in SUPPORTED_EXTENSIONS: paths.append(root)
            elif root.is_dir():
                try:
                    for p in root.rglob('*'):
                        if p.is_file():
                            if p.suffix.lower() in SUPPORTED_EXTENSIONS: paths.append(p)
                            else: unsupported+=1
                except OSError as exc: invalid_roots.append(f"Cannot scan {root}: {exc}")
            else: invalid_roots.append(f"Folder or supported file is missing or inaccessible: {root}")
        paths=sorted(set(p.resolve() for p in paths)); total=len(paths)
        counts={"discovered":total,"processed":0,"skipped":unsupported,"failed":len(invalid_roots),"chunks":0}
        for issue in invalid_roots: progress(error=issue)
        indexed_paths=set()
        for i,path in enumerate(paths,1):
            progress(current=str(path),counts=dict(counts),percent=int((i-1)*100/max(1,total)))
            try:
                stat=path.stat(); data=path.read_bytes(); digest=hashlib.sha256(data).hexdigest(); full=str(path)
                indexed_paths.add(full)
                old=self.db.get_document(user_id,full)
                if old and old['content_hash']==digest and old['modified_at']==datetime.fromtimestamp(stat.st_mtime).astimezone().isoformat(timespec="seconds") and old['file_size']==stat.st_size:
                    counts['skipped']+=1; continue
                text=normalize_text(self.reader.read(path)); chunks=self.chunker.split(text)
                vectors=self.embeddings.encode(chunks) if chunks else []
                metadata={"filename":path.name,"full_path":full,"extension":path.suffix.lower(),"file_size":stat.st_size,"modified_at":datetime.fromtimestamp(stat.st_mtime).astimezone().isoformat(timespec="seconds")}
                self.db.save_document(user_id,metadata,digest,chunks,vectors.tolist() if len(chunks) else []); counts['processed']+=1; counts['chunks']+=len(chunks)
            except Exception as exc:
                counts['failed']+=1; progress(error=f"{path}: {exc}")
            progress(current=str(path),counts=dict(counts),percent=int(i*100/max(1,total)))
        if remove_missing:
            # Only prune under the selected roots, never other indexed locations.
            old=self.db.list_documents(user_id)
            selected=[Path(x).resolve() for x in folders]
            remove_paths={d['full_path'] for d in old if any(Path(d['full_path']).is_relative_to(r) for r in selected if r.is_dir()) and not Path(d['full_path']).exists()}
            counts['removed_missing']=sum(self.db.remove_doc(user_id,d['id']) for d in old if d['full_path'] in remove_paths)
        progress(current="",counts=dict(counts),percent=100,done=True)
        return counts
