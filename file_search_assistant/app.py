"""CustomTkinter desktop UI for Lumen Search."""
from __future__ import annotations
import os, sys, queue, threading, subprocess
from pathlib import Path
from tkinter import filedialog, messagebox
import customtkinter as ctk
from .config import APP_NAME, VERSION, DATABASE_PATH, APP_DATA, MODEL_NAME, SUPPORTED_EXTENSIONS, COLORS
from .database import Database
from .embeddings import EmbeddingModel
from .search import SearchEngine
from .indexer import Indexer

ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")


def open_path(path, containing=False):
    p=Path(path)
    target=p.parent if containing else p
    try:
        if sys.platform.startswith("win"): os.startfile(str(target))
        elif sys.platform=="darwin": subprocess.Popen(["open",str(target)])
        else: subprocess.Popen(["xdg-open",str(target)])
    except Exception as exc: messagebox.showerror("Could not open",str(exc))


class AssistantApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        APP_DATA.mkdir(parents=True,exist_ok=True)
        self.title(APP_NAME); self.geometry("1250x800"); self.minsize(980,650); self.configure(fg_color=COLORS['bg'])
        self.db=Database(DATABASE_PATH); self.embedding=EmbeddingModel(MODEL_NAME); self.searcher=SearchEngine(self.db,self.embedding)
        self.user=None; self.page=""; self.index_queue=queue.Queue(); self.selected_result=None; self.query_var=ctk.StringVar()
        self.show_auth("welcome")

    def clear(self):
        for w in self.winfo_children(): w.destroy()

    def label(self,parent,text,size=14,color=None,bold=False,**kwargs):
        return ctk.CTkLabel(parent,text=text,font=ctk.CTkFont(size=size,weight="bold" if bold else "normal"),text_color=color or COLORS['text'],**kwargs)

    def card(self,parent,**kwargs):
        return ctk.CTkFrame(parent,fg_color=COLORS['card'],corner_radius=16,border_width=1,border_color=COLORS['border'],**kwargs)

    def button(self,parent,text,command,secondary=False,**kwargs):
        return ctk.CTkButton(parent,text=text,command=command,height=40,corner_radius=10,
            fg_color=COLORS['sidebar'] if secondary else COLORS['accent'],hover_color="#2563EB" if not secondary else "#1D2A40",
            border_width=1 if secondary else 0,border_color=COLORS['border'],font=ctk.CTkFont(size=13,weight="bold"),**kwargs)

    def input(self,parent,placeholder,show=None,**kwargs):
        return ctk.CTkEntry(parent,placeholder_text=placeholder,height=45,corner_radius=10,fg_color="#0E1728",border_color=COLORS['border'],show=show,**kwargs)

    def show_auth(self,mode):
        self.clear(); self.page="auth"
        wrap=ctk.CTkFrame(self,fg_color="transparent"); wrap.pack(fill="both",expand=True)
        left=ctk.CTkFrame(wrap,fg_color=COLORS['sidebar'],corner_radius=0,width=480); left.pack(side="left",fill="both"); left.pack_propagate(False)
        brand=ctk.CTkFrame(left,fg_color="transparent"); brand.pack(anchor="nw",padx=48,pady=42)
        self.label(brand,"✦  LUMEN",22,COLORS['text'],True).pack(anchor="w")
        self.label(left,"Your files,\nunderstood.",40,COLORS['text'],True,justify="left").pack(anchor="w",padx=48,pady=(120,14))
        self.label(left,"Find the right document by describing what you remember.\nPrivate by design. Search runs locally on this computer.",15,COLORS['muted'],justify="left",wraplength=360).pack(anchor="w",padx=48)
        self.label(left,"LOCAL SEMANTIC SEARCH  ·  YOUR DATA STAYS YOURS",10,COLORS['muted'],True).pack(side="bottom",anchor="w",padx=48,pady=38)
        pane=ctk.CTkFrame(wrap,fg_color="transparent"); pane.pack(side="left",fill="both",expand=True)
        box=ctk.CTkFrame(pane,fg_color="transparent",width=400,height=(360 if mode=="welcome" else 540)); box.place(relx=.5,rely=.5,anchor="center"); box.pack_propagate(False)
        if mode=="welcome":
            self.label(box,"Welcome to Lumen",30,COLORS['text'],True).pack(anchor="w")
            self.label(box,"A better way to find what’s on your computer.",14,COLORS['muted']).pack(anchor="w",pady=(8,30))
            self.button(box,"Sign in",lambda:self.show_auth("login")).pack(fill="x",pady=6)
            self.button(box,"Create an account",lambda:self.show_auth("signup"),True).pack(fill="x",pady=6)
            self.label(box,"Your index is private to your account on this device.",12,COLORS['muted']).pack(anchor="w",pady=(28,0))
            return
        signup=mode=="signup"
        self.label(box,"Create your account" if signup else "Welcome back",29,COLORS['text'],True).pack(anchor="w")
        self.label(box,"Start searching your documents locally." if signup else "Sign in to continue to your workspace.",14,COLORS['muted']).pack(anchor="w",pady=(7,24))
        name=self.input(box,"Full name") if signup else None
        if name: name.pack(fill="x",pady=6)
        email=self.input(box,"Email address"); email.pack(fill="x",pady=6)
        password=self.input(box,"Password",show="•"); password.pack(fill="x",pady=6)
        confirm=self.input(box,"Confirm password",show="•") if signup else None
        if confirm: confirm.pack(fill="x",pady=6)
        visible=ctk.BooleanVar(value=False)
        ctk.CTkCheckBox(box,text="Show password",variable=visible,command=lambda:(password.configure(show="" if visible.get() else "•"),confirm and confirm.configure(show="" if visible.get() else "•")),font=ctk.CTkFont(size=12),text_color=COLORS['muted'],checkbox_width=16,checkbox_height=16).pack(anchor="w",pady=(8,14))
        error=self.label(box,"",12,COLORS['red']); error.pack(anchor="w")
        def submit():
            e=email.get().strip(); pw=password.get()
            try:
                if signup:
                    if not name.get().strip(): raise ValueError("Please enter your name.")
                    if "@" not in e or "." not in e.split("@")[-1]: raise ValueError("Enter a valid email address.")
                    if len(pw)<8: raise ValueError("Use a password with at least 8 characters.")
                    if len(pw.encode())>72: raise ValueError("Password must be 72 bytes or fewer.")
                    if pw!=confirm.get(): raise ValueError("The passwords do not match.")
                    uid=self.db.signup(name.get(),e,pw); self.user=self.db.user(uid)
                else:
                    self.user=self.db.authenticate(e,pw)
                    if not self.user: raise ValueError("Email or password is incorrect.")
                self.show_main("Dashboard")
            except ValueError as ex: error.configure(text=str(ex))
            except Exception as ex: error.configure(text="An account with this email may already exist." if signup else str(ex))
        self.button(box,"Create account" if signup else "Sign in",submit).pack(fill="x",pady=(8,16))
        switch="Already have an account? Sign in" if signup else "New to Lumen? Create an account"
        self.button(box,switch,lambda:self.show_auth("login" if signup else "signup"),True).pack(fill="x")

    def show_main(self,page):
        ctk.set_appearance_mode(self.db.setting(self.user['id'],"theme","Dark").lower())
        self.clear(); self.page=page
        shell=ctk.CTkFrame(self,fg_color="transparent"); shell.pack(fill="both",expand=True)
        side=ctk.CTkFrame(shell,fg_color=COLORS['sidebar'],width=228,corner_radius=0); side.pack(side="left",fill="y"); side.pack_propagate(False)
        brand=ctk.CTkFrame(side,fg_color="transparent"); brand.pack(fill="x",padx=22,pady=(24,34))
        self.label(brand,"✦",23,COLORS['accent'],True).pack(side="left"); self.label(brand,"LUMEN",18,COLORS['text'],True).pack(side="left",padx=9)
        self.label(side,"WORKSPACE",10,COLORS['muted'],True).pack(anchor="w",padx=22,pady=(0,10))
        nav=[("⌂","Dashboard"),("⌕","AI Search"),("▤","My Files"),("＋","Index Folder"),("◷","Search History")]
        for icon,title in nav:
            active=title==page
            ctk.CTkButton(side,text=f"{icon}   {title}",command=lambda p=title:self.navigate(p),anchor="w",height=42,corner_radius=9,fg_color="#1B2C49" if active else "transparent",hover_color="#1B2C49",text_color=COLORS['text'] if active else COLORS['muted'],font=ctk.CTkFont(size=13,weight="bold" if active else "normal")).pack(fill="x",padx=12,pady=3)
        spacer=ctk.CTkFrame(side,fg_color="transparent"); spacer.pack(fill="both",expand=True)
        for title in ("Settings","Profile"):
            ctk.CTkButton(side,text=f"⚙   {title}",command=lambda p=title:self.navigate(p),anchor="w",height=40,corner_radius=9,fg_color="#1B2C49" if page==title else "transparent",hover_color="#1B2C49",text_color=COLORS['muted']).pack(fill="x",padx=12,pady=2)
        userbox=ctk.CTkFrame(side,fg_color=COLORS['card'],corner_radius=12); userbox.pack(fill="x",padx=12,pady=18)
        self.label(userbox,(self.user['name'][:1] or "U").upper(),16,COLORS['accent'],True,width=34,height=34,fg_color="#1C3357",corner_radius=17).pack(side="left",padx=10,pady=10)
        tx=ctk.CTkFrame(userbox,fg_color="transparent"); tx.pack(side="left",fill="x",expand=True)
        self.label(tx,self.user['name'],12,COLORS['text'],True).pack(anchor="w"); self.label(tx,"Local account",10,COLORS['muted']).pack(anchor="w")
        content=ctk.CTkFrame(shell,fg_color=COLORS['bg'],corner_radius=0); content.pack(side="left",fill="both",expand=True)
        self.content=ctk.CTkScrollableFrame(content,fg_color="transparent",corner_radius=0); self.content.pack(fill="both",expand=True,padx=28,pady=22)
        self.render_page(page)

    def navigate(self,page): self.show_main(page)

    def header(self,title,subtitle):
        row=ctk.CTkFrame(self.content,fg_color="transparent"); row.pack(fill="x",pady=(3,22))
        inner=ctk.CTkFrame(row,fg_color="transparent"); inner.pack(side="left")
        self.label(inner,title,27,COLORS['text'],True).pack(anchor="w"); self.label(inner,subtitle,13,COLORS['muted']).pack(anchor="w",pady=(4,0))

    def render_page(self,page):
        if page=="Dashboard": self.page_dashboard()
        elif page=="AI Search": self.page_search()
        elif page=="My Files": self.page_files()
        elif page=="Index Folder": self.page_index()
        elif page=="Search History": self.page_history()
        elif page=="Settings": self.page_settings()
        elif page=="Profile": self.page_profile()

    def page_dashboard(self):
        self.header(f"Good to see you, {self.user['name'].split()[0]}","Your personal document workspace")
        stats=self.db.stats(self.user['id']); row=ctk.CTkFrame(self.content,fg_color="transparent"); row.pack(fill="x",pady=(0,18))
        values=[("Indexed files",stats['files'],"Documents available to search"),("Document chunks",stats['chunks'],"Semantic passages indexed"),("Formats supported",4,"TXT · PDF · DOCX · PPTX")]
        for title,value,sub in values:
            c=self.card(row); c.pack(side="left",fill="both",expand=True,padx=(0,12)); self.label(c,title,12,COLORS['muted']).pack(anchor="w",padx=18,pady=(16,2)); self.label(c,str(value),28,COLORS['text'],True).pack(anchor="w",padx=18); self.label(c,sub,11,COLORS['muted']).pack(anchor="w",padx=18,pady=(1,16))
        search=self.card(self.content); search.pack(fill="x",pady=(0,18)); self.label(search,"What are you looking for?",17,COLORS['text'],True).pack(anchor="w",padx=20,pady=(18,5)); self.label(search,"Describe a topic, idea, or detail you remember from a document.",12,COLORS['muted']).pack(anchor="w",padx=20,pady=(0,13))
        bar=ctk.CTkFrame(search,fg_color="transparent"); bar.pack(fill="x",padx=20,pady=(0,18)); ent=self.input(bar,"e.g. notes about database normalization"); ent.pack(side="left",fill="x",expand=True,padx=(0,10)); ent.bind("<Return>",lambda e:self.launch_search(ent.get())); self.button(bar,"⌕  Search",lambda:self.launch_search(ent.get()),width=130).pack(side="left")
        actions=ctk.CTkFrame(self.content,fg_color="transparent"); actions.pack(fill="x",pady=(0,17)); self.button(actions,"＋  Index a folder",lambda:self.navigate("Index Folder"),width=170).pack(side="left"); self.label(actions,"Last indexed: "+(stats['last_indexed'] or "Never"),12,COLORS['muted']).pack(side="left",padx=16)
        cols=ctk.CTkFrame(self.content,fg_color="transparent"); cols.pack(fill="both",expand=True)
        for title,docs in (("Recently indexed",self.db.list_documents(self.user['id'])[:5]),("Recent searches",self.db.history(self.user['id'],5))):
            c=self.card(cols); c.pack(side="left",fill="both",expand=True,padx=(0,12)); self.label(c,title,15,COLORS['text'],True).pack(anchor="w",padx=18,pady=(16,9))
            if title=="Recently indexed":
                for d in docs: self.label(c,"▤  "+d['filename'],12,COLORS['muted'],anchor="w").pack(fill="x",padx=18,pady=6)
            else:
                for h in docs: self.label(c,"⌕  "+h['query'],12,COLORS['muted'],anchor="w").pack(fill="x",padx=18,pady=6)
            if not docs: self.label(c,"Nothing here yet",12,COLORS['muted']).pack(anchor="w",padx=18,pady=6)

    def page_search(self,query=""):
        self.header("AI Search","Search by meaning using your local semantic index")
        bar=ctk.CTkFrame(self.content,fg_color="transparent"); bar.pack(fill="x",pady=(0,12))
        ent=self.input(bar,"Describe the document or topic you remember"); ent.pack(side="left",fill="x",expand=True,padx=(0,10)); ent.insert(0,query); ent.bind("<Return>",lambda e:self.launch_search(ent.get()))
        ext=ctk.StringVar(value="All types"); ctk.CTkOptionMenu(bar,values=["All types"]+sorted(SUPPORTED_EXTENSIONS),variable=ext,width=135,fg_color=COLORS['card'],button_color="#263A59").pack(side="left",padx=(0,10))
        self.button(bar,"⌕  Search",lambda:self.launch_search(ent.get(),ext.get()),width=135).pack(side="left")
        self.result_area=ctk.CTkFrame(self.content,fg_color="transparent"); self.result_area.pack(fill="both",expand=True)
        if query: self.launch_search(query)
        else: self.label(self.result_area,"Try a natural language query, such as “notes explaining normalization”.",13,COLORS['muted']).pack(anchor="w",pady=20)

    def launch_search(self,query,extension="All types"):
        if not query.strip(): messagebox.showinfo("Search","Enter a query to search your indexed documents."); return
        self.navigate("AI Search")
        # Recreate query UI with filter, then run against captured values.
        self.after(100,lambda:self._run_search(query,extension))

    def _run_search(self,query,extension):
        for w in self.result_area.winfo_children(): w.destroy()
        self.label(self.result_area,"Searching your local index…",13,COLORS['muted']).pack(anchor="w",pady=16)
        def work():
            try: result=self.searcher.search(self.user['id'],query,extension); self.db.add_history(self.user['id'],query,len(result)); self.after(0,lambda:self.show_results(query,result))
            except Exception as exc: self.after(0,lambda:self.show_search_error(str(exc)))
        threading.Thread(target=work,daemon=True).start()

    def show_search_error(self,error):
        for w in self.result_area.winfo_children():w.destroy()
        self.label(self.result_area,"Search could not run",18,COLORS['text'],True).pack(anchor="w",pady=(10,5)); self.label(self.result_area,error,12,COLORS['red'],wraplength=700,justify="left").pack(anchor="w")
        self.label(self.result_area,"The semantic model is loaded on the first search. Install dependencies and allow its initial model download if needed.",12,COLORS['muted'],wraplength=700,justify="left").pack(anchor="w",pady=10)

    def show_results(self,query,results):
        for w in self.result_area.winfo_children():w.destroy()
        self.label(self.result_area,f"{len(results)} relevant result{'s' if len(results)!=1 else ''} for “{query}”",14,COLORS['muted']).pack(anchor="w",pady=(0,10))
        if not results:
            self.label(self.result_area,"No matching indexed documents found",18,COLORS['text'],True).pack(anchor="w",pady=15); self.label(self.result_area,"Try a broader query or index another folder.",12,COLORS['muted']).pack(anchor="w"); return
        split=ctk.CTkFrame(self.result_area,fg_color="transparent"); split.pack(fill="both",expand=True)
        listing=ctk.CTkFrame(split,fg_color="transparent"); listing.pack(side="left",fill="both",expand=True,padx=(0,12))
        details=self.card(split,width=320); details.pack(side="right",fill="y"); details.pack_propagate(False)
        for result in results:
            c=self.card(listing); c.pack(fill="x",pady=5); c.bind("<Button-1>",lambda e,r=result:self.show_detail(details,r))
            self.label(c,"▤  "+result['filename'],14,COLORS['text'],True,anchor="w").pack(fill="x",padx=16,pady=(12,4)); self.label(c,f"{result['extension'].upper()}   ·   {result['score']*100:.1f}% relevance   ·   Modified {result['modified_at'][:10]}",11,COLORS['accent'],True,anchor="w").pack(fill="x",padx=16); self.label(c,result['excerpt'],12,COLORS['muted'],anchor="w",justify="left",wraplength=700).pack(fill="x",padx=16,pady=(7,4)); self.label(c,result['full_path'],10,COLORS['muted'],anchor="w",wraplength=700).pack(fill="x",padx=16,pady=(0,12))
            for child in c.winfo_children(): child.bind("<Button-1>",lambda e,r=result:self.show_detail(details,r))
        self.show_detail(details,results[0])

    def show_detail(self,panel,r):
        for w in panel.winfo_children():w.destroy()
        self.label(panel,"DOCUMENT DETAILS",10,COLORS['muted'],True).pack(anchor="w",padx=17,pady=(17,8)); self.label(panel,r['filename'],17,COLORS['text'],True,wraplength=280,justify="left").pack(anchor="w",padx=17); self.label(panel,f"{r['extension'].upper()}  ·  {r['score']*100:.1f}% relevance",12,COLORS['accent'],True).pack(anchor="w",padx=17,pady=8)
        self.label(panel,"LOCATION",10,COLORS['muted'],True).pack(anchor="w",padx=17,pady=(10,4)); self.label(panel,r['full_path'],11,COLORS['muted'],wraplength=280,justify="left").pack(anchor="w",padx=17)
        self.label(panel,f"Modified {r['modified_at'][:10]}  ·  {self.size_text(r['file_size'])}",11,COLORS['muted']).pack(anchor="w",padx=17,pady=(8,0))
        self.label(panel,"MATCHING EXCERPT",10,COLORS['muted'],True).pack(anchor="w",padx=17,pady=(18,5)); self.label(panel,r['excerpt'],12,COLORS['text'],wraplength=280,justify="left").pack(anchor="w",padx=17)
        box=ctk.CTkFrame(panel,fg_color="transparent"); box.pack(side="bottom",fill="x",padx=14,pady=14)
        self.button(box,"Open file",lambda:open_path(r['full_path'])).pack(fill="x",pady=4); self.button(box,"Open containing folder",lambda:open_path(r['full_path'],True),True).pack(fill="x",pady=4)

    def page_files(self):
        self.header("My Files","Manage the documents in your private search index")
        bar=ctk.CTkFrame(self.content,fg_color="transparent"); bar.pack(fill="x",pady=(0,13)); search=self.input(bar,"Filter by filename or folder"); search.pack(side="left",fill="x",expand=True,padx=(0,9)); ext=ctk.StringVar(value="All types"); ctk.CTkOptionMenu(bar,values=["All types"]+sorted(SUPPORTED_EXTENSIONS),variable=ext,width=140,fg_color=COLORS['card'],button_color="#263A59",command=lambda _:render()).pack(side="left",padx=(0,9)); self.button(bar,"＋  Index folder",lambda:self.navigate("Index Folder"),width=140).pack(side="left")
        container=self.card(self.content); container.pack(fill="both",expand=True); table=ctk.CTkFrame(container,fg_color="transparent"); table.pack(fill="both",expand=True,padx=10,pady=10)
        def render(*_):
            for w in table.winfo_children():w.destroy()
            headers=ctk.CTkFrame(table,fg_color=COLORS['sidebar'],corner_radius=8); headers.pack(fill="x",pady=(0,5))
            for t,w in (("Filename",3),("Type",1),("Size",1),("Folder",3),("Status",1),("Modified",2),("",2)):self.label(headers,t,11,COLORS['muted'],True,anchor="w").pack(side="left",fill="x",expand=True,padx=8,pady=11)
            docs=self.db.list_documents(self.user['id'],ext.get(),search.get())
            for d in docs:
                row=ctk.CTkFrame(table,fg_color=COLORS['card'],corner_radius=8); row.pack(fill="x",pady=3)
                vals=[d['filename'],d['extension'].upper(),self.size_text(d['file_size']),str(Path(d['full_path']).parent),d['indexing_status'],d['modified_at'][:10]]
                for val in vals:self.label(row,val,11,COLORS['text'] if val==d['filename'] else COLORS['muted'],anchor="w",wraplength=180).pack(side="left",fill="x",expand=True,padx=8,pady=11)
                actions=ctk.CTkFrame(row,fg_color="transparent"); actions.pack(side="left",padx=5)
                ctk.CTkButton(actions,text="Open",width=48,height=28,command=lambda p=d['full_path']:open_path(p)).pack(side="left",padx=2)
                ctk.CTkButton(actions,text="Folder",width=55,height=28,command=lambda p=d['full_path']:open_path(p,True)).pack(side="left",padx=2)
                ctk.CTkButton(actions,text="Remove",width=60,height=28,fg_color="#4A2029",hover_color="#6A2934",command=lambda x=d:self.delete_doc(x)).pack(side="left",padx=2)
            if not docs:self.label(table,"No indexed documents yet.",13,COLORS['muted']).pack(anchor="w",padx=10,pady=20)
        search.bind("<KeyRelease>",render); render()
        actions=ctk.CTkFrame(self.content,fg_color="transparent"); actions.pack(fill="x",pady=12); self.button(actions,"Remove missing files",lambda:self.remove_missing(),True).pack(side="left"); self.button(actions,"Clear my index",lambda:self.clear_index(),True).pack(side="left",padx=8)

    @staticmethod
    def size_text(n): return f"{n/1024:.0f} KB" if n<1024*1024 else f"{n/1024/1024:.1f} MB"
    def delete_doc(self,d):
        if messagebox.askyesno("Remove index record",f"Remove {d['filename']} from your index? The original file will remain untouched."):
            self.db.remove_doc(self.user['id'],d['id']); self.navigate("My Files")
    def remove_missing(self):
        docs=self.db.list_documents(self.user['id']); ids=[d for d in docs if not Path(d['full_path']).exists()]
        if messagebox.askyesno("Remove missing records",f"Remove {len(ids)} index record(s) whose original files are missing?"):
            for d in ids:self.db.remove_doc(self.user['id'],d['id'])
            self.navigate("My Files")
    def clear_index(self):
        if messagebox.askyesno("Clear index", "Remove every document and embedding from your account index? Original files will not be deleted."):
            self.db.clear_index(self.user['id']); self.navigate("My Files")

    def page_index(self):
        self.header("Index Folder","Choose one or more folders to build or update your local index")
        top=self.card(self.content); top.pack(fill="x",pady=(0,13)); self.label(top,"Selected folders",15,COLORS['text'],True).pack(anchor="w",padx=18,pady=(16,7))
        self.folders=ctk.CTkTextbox(top,height=72,fg_color="#0E1728",border_width=1,border_color=COLORS['border'],corner_radius=9); self.folders.pack(fill="x",padx=18,pady=(0,8))
        bar=ctk.CTkFrame(top,fg_color="transparent"); bar.pack(fill="x",padx=18,pady=(0,15)); self.button(bar,"Browse folder…",self.pick_folders,True,width=140).pack(side="left"); self.button(bar,"Start indexing",self.start_index,width=140).pack(side="left",padx=8); self.remove_missing_var=ctk.BooleanVar(value=False); ctk.CTkCheckBox(bar,text="Remove missing files under selected folders",variable=self.remove_missing_var,text_color=COLORS['muted'],font=ctk.CTkFont(size=12)).pack(side="left",padx=10)
        progress=self.card(self.content); progress.pack(fill="x"); self.label(progress,"Indexing progress",15,COLORS['text'],True).pack(anchor="w",padx=18,pady=(16,7)); self.index_status=self.label(progress,"Ready when you are",12,COLORS['muted']); self.index_status.pack(anchor="w",padx=18,pady=4); self.index_bar=ctk.CTkProgressBar(progress,progress_color=COLORS['accent'],fg_color="#25344D"); self.index_bar.set(0); self.index_bar.pack(fill="x",padx=18,pady=9); self.index_count=self.label(progress,"0 discovered  ·  0 processed  ·  0 skipped  ·  0 failed",12,COLORS['muted']); self.index_count.pack(anchor="w",padx=18,pady=(2,7)); self.current_file=self.label(progress,"",11,COLORS['muted'],wraplength=750,justify="left"); self.current_file.pack(anchor="w",padx=18,pady=(0,16))
        self.after(100,self.poll_index)

    def pick_folders(self):
        folders=[]
        while True:
            value=filedialog.askdirectory(title="Select a folder to index",mustexist=True)
            if not value:break
            folders.append(value)
            if not messagebox.askyesno("Add another folder?","Would you like to select another folder?"):break
        if folders:self.folders.insert("end",("\n" if self.folders.get("1.0","end-1c") else "")+"\n".join(folders))

    def start_index(self):
        folders=[x.strip() for x in self.folders.get("1.0","end-1c").splitlines() if x.strip()]
        if not folders:messagebox.showinfo("Choose folders","Select one or more folders first.");return
        self.index_bar.set(0); self.index_status.configure(text="Starting…")
        size=int(self.db.setting(self.user['id'],"chunk_size",400)); overlap=int(self.db.setting(self.user['id'],"chunk_overlap",80)); indexer=Indexer(self.db,self.embedding,size,overlap); prune=self.remove_missing_var.get()
        def work():
            try:indexer.index(self.user['id'],folders,progress=lambda **event:self.index_queue.put(event),remove_missing=prune)
            except Exception as ex:self.index_queue.put({"fatal":str(ex),"done":True})
        threading.Thread(target=work,daemon=True).start()

    def poll_index(self):
        try:
            while True:
                e=self.index_queue.get_nowait()
                if "fatal" in e:self.index_status.configure(text="Indexing stopped: "+e['fatal'],text_color=COLORS['red']);continue
                if "error" in e:self.current_file.configure(text=e['error']);continue
                counts=e.get('counts',{}); percent=e.get('percent',0); self.index_bar.set(percent/100); self.index_status.configure(text="Index complete · 100%" if e.get('done') else f"Indexing documents… {percent}%")
                self.index_count.configure(text=f"{counts.get('discovered',0)} discovered  ·  {counts.get('processed',0)} processed  ·  {counts.get('skipped',0)} skipped  ·  {counts.get('failed',0)} failed")
                self.current_file.configure(text=("Complete. " if e.get('done') else "Now processing: ")+e.get('current',''))
                if e.get('done'):
                    self.index_status.configure(text=f"Complete · {counts.get('processed',0)} indexed, {counts.get('skipped',0)} skipped, {counts.get('failed',0)} failed")
                    if self.page=="Index Folder":self.after(800,self.refresh_index_stats)
        except queue.Empty:pass
        if self.page=="Index Folder":self.after(100,self.poll_index)

    def refresh_index_stats(self):
        # Update dashboard if the user navigated to it after indexing.
        if self.page=="Dashboard":self.show_main("Dashboard")

    def page_history(self):
        self.header("Search History","Queries you have searched with this account")
        bar=ctk.CTkFrame(self.content,fg_color="transparent");bar.pack(fill="x",pady=(0,12)); self.button(bar,"Clear history",self.clear_history,True).pack(side="right")
        for item in self.db.history(self.user['id']):
            row=self.card(self.content);row.pack(fill="x",pady=5);self.label(row,"⌕  "+item['query'],14,COLORS['text'],True,anchor="w").pack(side="left",padx=16,pady=14);self.label(row,f"{item['result_count']} results  ·  {item['created_at']}",11,COLORS['muted']).pack(side="left",padx=12);self.button(row,"Repeat",lambda q=item['query']:self.launch_search(q),True,width=75,height=32).pack(side="right",padx=5,pady=8);self.button(row,"×",lambda i=item['id']:self.delete_history(i),True,width=36,height=32).pack(side="right",padx=(5,10),pady=8)
        if not self.db.history(self.user['id']):self.label(self.content,"Your searches will appear here.",13,COLORS['muted']).pack(anchor="w")
    def delete_history(self,row_id):self.db.delete_history(self.user['id'],row_id);self.navigate("Search History")
    def clear_history(self):
        if messagebox.askyesno("Clear search history","Delete all saved searches for this account?"):self.db.clear_history(self.user['id']);self.navigate("Search History")

    def page_settings(self):
        self.header("Settings","Application preferences and local model status")
        theme=self.card(self.content);theme.pack(fill="x",pady=(0,12));self.label(theme,"Appearance",16,COLORS['text'],True).pack(anchor="w",padx=18,pady=(15,4));self.label(theme,"Choose the application theme",12,COLORS['muted']).pack(anchor="w",padx=18)
        appearance=ctk.StringVar(value=self.db.setting(self.user['id'],"theme","Dark"));menu=ctk.CTkOptionMenu(theme,values=["Dark","Light","System"],variable=appearance,fg_color=COLORS['sidebar'],button_color="#263A59",command=lambda value:(ctk.set_appearance_mode(value.lower()),self.db.set_setting(self.user['id'],"theme",value)));menu.pack(anchor="w",padx=18,pady=(8,15))
        m=self.card(self.content);m.pack(fill="x",pady=(0,12));self.label(m,"AI embedding model",16,COLORS['text'],True).pack(anchor="w",padx=18,pady=(17,4));self.label(m,MODEL_NAME,13,COLORS['accent']).pack(anchor="w",padx=18);self.label(m,self.embedding.status,12,COLORS['muted'],wraplength=750,justify="left").pack(anchor="w",padx=18,pady=(6,15))
        c=self.card(self.content);c.pack(fill="x",pady=(0,12));self.label(c,"Indexing preferences",16,COLORS['text'],True).pack(anchor="w",padx=18,pady=(16,10));row=ctk.CTkFrame(c,fg_color="transparent");row.pack(anchor="w",padx=18,pady=(0,16));self.label(row,"Chunk size",12,COLORS['muted']).pack(side="left");size=ctk.CTkEntry(row,width=70);size.insert(0,self.db.setting(self.user['id'],"chunk_size",400));size.pack(side="left",padx=8);self.label(row,"Overlap",12,COLORS['muted']).pack(side="left",padx=(12,0));over=ctk.CTkEntry(row,width=70);over.insert(0,self.db.setting(self.user['id'],"chunk_overlap",80));over.pack(side="left",padx=8)
        def save():
            try:
                a,b=int(size.get()),int(over.get())
                if a<50 or a>2000 or b<0 or b>=a:raise ValueError()
                self.db.set_setting(self.user['id'],"chunk_size",a);self.db.set_setting(self.user['id'],"chunk_overlap",b);messagebox.showinfo("Saved","Chunking preferences saved. They apply to newly indexed or updated files.")
            except ValueError:messagebox.showerror("Invalid values","Chunk size must be 50–2000 and overlap must be lower than chunk size.")
        self.button(row,"Save preferences",save,width=145).pack(side="left",padx=10)
        stats=self.db.stats(self.user['id']);d=self.card(self.content);d.pack(fill="x",pady=(0,12));self.label(d,"Local database",16,COLORS['text'],True).pack(anchor="w",padx=18,pady=(16,5));self.label(d,f"{DATABASE_PATH}\n{stats['files']} documents  ·  {stats['chunks']} chunks  ·  {self.size_text(stats['bytes'])} indexed",12,COLORS['muted'],wraplength=750,justify="left").pack(anchor="w",padx=18,pady=(0,15))
        privacy=self.card(self.content);privacy.pack(fill="x");self.label(privacy,"Privacy",16,COLORS['text'],True).pack(anchor="w",padx=18,pady=(16,5));self.label(privacy,"Documents, extracted text, embeddings, and search history are stored locally in SQLite. Semantic inference runs on this computer. The model is downloaded once from Hugging Face when first needed; no paid AI service is used.",12,COLORS['muted'],wraplength=750,justify="left").pack(anchor="w",padx=18,pady=(0,15));self.label(self.content,f"Lumen Search · Version {VERSION} · Supported formats: TXT, PDF, DOCX, PPTX",11,COLORS['muted']).pack(anchor="w",pady=14)

    def page_profile(self):
        self.header("Profile","Your local account")
        c=self.card(self.content);c.pack(fill="x");
        for label,value in (("Name",self.user['name']),("Email",self.user['email']),("Account created",self.user['created_at'])):
            self.label(c,label.upper(),10,COLORS['muted'],True).pack(anchor="w",padx=20,pady=(17,3));self.label(c,value,14,COLORS['text']).pack(anchor="w",padx=20)
        self.button(c,"Log out",self.logout,True,width=125).pack(anchor="w",padx=20,pady=22)
    def logout(self):self.user=None;self.show_auth("welcome")


def main():
    AssistantApp().mainloop()


if __name__=="__main__":main()
