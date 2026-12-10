"""SQLite persistence. Every document access is scoped through its owning user."""
from __future__ import annotations
import sqlite3, struct
from contextlib import contextmanager
from pathlib import Path
from datetime import datetime, timezone
import bcrypt


def now_iso(): return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


class Database:
    def __init__(self, path: str | Path):
        self.path = Path(path); self.path.parent.mkdir(parents=True, exist_ok=True)
        self.initialize()

    @contextmanager
    def connect(self):
        db = sqlite3.connect(self.path, timeout=30)
        db.row_factory = sqlite3.Row; db.execute("PRAGMA foreign_keys=ON"); db.execute("PRAGMA journal_mode=WAL")
        try:
            yield db; db.commit()
        except Exception:
            db.rollback(); raise
        finally: db.close()

    def initialize(self):
        with self.connect() as c:
            c.executescript("""
            CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, name TEXT NOT NULL, email TEXT NOT NULL COLLATE NOCASE UNIQUE, password_hash BLOB NOT NULL, created_at TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS documents(id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE, filename TEXT NOT NULL, full_path TEXT NOT NULL, extension TEXT NOT NULL, file_size INTEGER NOT NULL, modified_at TEXT NOT NULL, content_hash TEXT NOT NULL, indexing_status TEXT NOT NULL DEFAULT 'indexed', indexed_at TEXT NOT NULL, UNIQUE(user_id, full_path));
            CREATE INDEX IF NOT EXISTS documents_user_extension ON documents(user_id, extension);
            CREATE TABLE IF NOT EXISTS chunks(id INTEGER PRIMARY KEY, document_id INTEGER NOT NULL REFERENCES documents(id) ON DELETE CASCADE, chunk_index INTEGER NOT NULL, chunk_text TEXT NOT NULL, embedding BLOB NOT NULL, UNIQUE(document_id, chunk_index));
            CREATE INDEX IF NOT EXISTS chunks_document ON chunks(document_id);
            CREATE TABLE IF NOT EXISTS search_history(id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE, query TEXT NOT NULL, created_at TEXT NOT NULL, result_count INTEGER NOT NULL DEFAULT 0);
            CREATE INDEX IF NOT EXISTS history_user_date ON search_history(user_id, created_at DESC);
            CREATE TABLE IF NOT EXISTS user_settings(user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE, key TEXT NOT NULL, value TEXT NOT NULL, PRIMARY KEY(user_id,key));
            CREATE TABLE IF NOT EXISTS app_metadata(key TEXT PRIMARY KEY, value TEXT NOT NULL);
            """)

    def signup(self, name, email, password):
        encoded = bcrypt.hashpw(password.encode(), bcrypt.gensalt(rounds=12))
        with self.connect() as c:
            cur = c.execute("INSERT INTO users(name,email,password_hash,created_at) VALUES(?,?,?,?)", (name.strip(),email.strip().lower(),encoded,now_iso()))
            return cur.lastrowid

    def authenticate(self, email, password):
        with self.connect() as c: row=c.execute("SELECT * FROM users WHERE email=?",(email.strip().lower(),)).fetchone()
        if row and bcrypt.checkpw(password.encode(), row["password_hash"]): return dict(row)
        return None

    def user(self, user_id):
        with self.connect() as c: row=c.execute("SELECT id,name,email,created_at FROM users WHERE id=?",(user_id,)).fetchone()
        return dict(row) if row else None

    def get_document(self, user_id, path):
        with self.connect() as c: row=c.execute("SELECT * FROM documents WHERE user_id=? AND full_path=?",(user_id,str(path))).fetchone()
        return dict(row) if row else None

    def save_document(self, user_id, metadata, content_hash, chunks, embeddings):
        with self.connect() as c:
            row=c.execute("SELECT id FROM documents WHERE user_id=? AND full_path=?",(user_id,metadata['full_path'])).fetchone()
            values=(metadata['filename'],metadata['full_path'],metadata['extension'],metadata['file_size'],metadata['modified_at'],content_hash,'indexed',now_iso())
            if row:
                doc_id=row['id']; c.execute("UPDATE documents SET filename=?,full_path=?,extension=?,file_size=?,modified_at=?,content_hash=?,indexing_status=?,indexed_at=? WHERE id=?",values+(doc_id,)); c.execute("DELETE FROM chunks WHERE document_id=?",(doc_id,))
            else:
                cur=c.execute("INSERT INTO documents(user_id,filename,full_path,extension,file_size,modified_at,content_hash,indexing_status,indexed_at) VALUES(?,?,?,?,?,?,?,?,?)",(user_id,)+values); doc_id=cur.lastrowid
            c.executemany("INSERT INTO chunks(document_id,chunk_index,chunk_text,embedding) VALUES(?,?,?,?)",[(doc_id,i,t,struct.pack(f"{len(v)}f",*v)) for i,(t,v) in enumerate(zip(chunks,embeddings))])
            return doc_id

    def remove_doc(self,user_id,doc_id):
        with self.connect() as c: return c.execute("DELETE FROM documents WHERE id=? AND user_id=?",(doc_id,user_id)).rowcount > 0
    def remove_missing(self,user_id,existing_paths):
        with self.connect() as c:
            rows=c.execute("SELECT id,full_path FROM documents WHERE user_id=?",(user_id,)).fetchall()
            ids=[r['id'] for r in rows if r['full_path'] not in existing_paths]
            c.executemany("DELETE FROM documents WHERE id=? AND user_id=?",[(x,user_id) for x in ids]); return len(ids)
    def clear_index(self,user_id):
        with self.connect() as c: return c.execute("DELETE FROM documents WHERE user_id=?",(user_id,)).rowcount
    def list_documents(self,user_id,extension=None,search=None,sort="filename"):
        order="filename COLLATE NOCASE" if sort=="filename" else "indexed_at DESC"
        sql=f"SELECT * FROM documents WHERE user_id=?"; args=[user_id]
        if extension and extension!="All types": sql+=" AND extension=?"; args.append(extension)
        if search: sql+=" AND (filename LIKE ? OR full_path LIKE ?)"; args.extend([f"%{search}%"]*2)
        sql+=f" ORDER BY {order}"
        with self.connect() as c: return [dict(x) for x in c.execute(sql,args).fetchall()]
    def stats(self,user_id):
        with self.connect() as c:
            d=c.execute("SELECT COUNT(*) n, COALESCE(SUM(file_size),0) bytes, MAX(indexed_at) last FROM documents WHERE user_id=?",(user_id,)).fetchone()
            chunks=c.execute("SELECT COUNT(*) n FROM chunks JOIN documents ON documents.id=chunks.document_id WHERE user_id=?",(user_id,)).fetchone()['n']
        return {"files":d['n'],"bytes":d['bytes'],"chunks":chunks,"last_indexed":d['last']}
    def vector_rows(self,user_id):
        with self.connect() as c:
            return [dict(r) for r in c.execute("SELECT d.id document_id,d.filename,d.full_path,d.extension,d.file_size,d.modified_at,c.chunk_text,c.embedding,c.chunk_index FROM documents d JOIN chunks c ON c.document_id=d.id WHERE d.user_id=?",(user_id,)).fetchall()]
    def add_history(self,user_id,query,count):
        with self.connect() as c: c.execute("INSERT INTO search_history(user_id,query,created_at,result_count) VALUES(?,?,?,?)",(user_id,query,now_iso(),count))
    def history(self,user_id,limit=100):
        with self.connect() as c: return [dict(r) for r in c.execute("SELECT * FROM search_history WHERE user_id=? ORDER BY id DESC LIMIT ?",(user_id,limit)).fetchall()]
    def delete_history(self,user_id,row_id):
        with self.connect() as c: return c.execute("DELETE FROM search_history WHERE id=? AND user_id=?",(row_id,user_id)).rowcount>0
    def clear_history(self,user_id):
        with self.connect() as c: return c.execute("DELETE FROM search_history WHERE user_id=?",(user_id,)).rowcount
    def setting(self,user_id,key,default):
        with self.connect() as c: row=c.execute("SELECT value FROM user_settings WHERE user_id=? AND key=?",(user_id,key)).fetchone()
        return row['value'] if row else default
    def set_setting(self,user_id,key,value):
        with self.connect() as c: c.execute("INSERT INTO user_settings VALUES(?,?,?) ON CONFLICT(user_id,key) DO UPDATE SET value=excluded.value",(user_id,key,str(value)))
    def chunk_count(self,user_id): return self.stats(user_id)['chunks']
