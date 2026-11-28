from fastapi import FastAPI, Depends, HTTPException, UploadFile, File
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
from sqlalchemy import text, or_
from pgvector.sqlalchemy import Vector
from pathlib import Path
from io import BytesIO
import json, csv
from .config import settings
from .database import Base, engine, get_db
from .models import User, Workspace, Membership, Memory, Chunk, Activity
from .schemas import RegisterIn, LoginIn, WorkspaceIn, MemoryIn, MemoryUpdate, RecallIn, InviteIn
from .security import current_user, hash_password, verify_password, create_token, require_membership
from .ai import embed_text, split_text, generate_answer

app = FastAPI(title=settings.app_name, version="1.0.0", description="Universal AI memory and knowledge platform")
app.add_middleware(CORSMiddleware, allow_origins=settings.origins, allow_credentials=True, allow_methods=["*"], allow_headers=["*"])

@app.on_event("startup")
def startup():
    with engine.begin() as conn:
        conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
    Base.metadata.create_all(bind=engine)

@app.get("/health")
def health(): return {"status":"ok", "app":settings.app_name}

@app.post("/api/auth/register")
def register(data: RegisterIn, db: Session = Depends(get_db)):
    if db.query(User).filter_by(email=data.email.lower()).first(): raise HTTPException(409,"Email already registered")
    user=User(email=data.email.lower(), full_name=data.full_name.strip(), password_hash=hash_password(data.password)); db.add(user); db.flush()
    ws=Workspace(name="Personal",kind="personal",owner_id=user.id); db.add(ws); db.flush(); db.add(Membership(workspace_id=ws.id,user_id=user.id,role="owner")); db.commit()
    return {"token":create_token(user.id),"user":{"id":user.id,"email":user.email,"full_name":user.full_name}}

@app.post("/api/auth/login")
def login(data: LoginIn, db: Session = Depends(get_db)):
    user=db.query(User).filter_by(email=data.email.lower()).first()
    if not user or not verify_password(data.password,user.password_hash): raise HTTPException(401,"Incorrect email or password")
    return {"token":create_token(user.id),"user":{"id":user.id,"email":user.email,"full_name":user.full_name}}

@app.get("/api/me")
def me(user: User=Depends(current_user)): return {"id":user.id,"email":user.email,"full_name":user.full_name}

@app.get("/api/workspaces")
def list_workspaces(db:Session=Depends(get_db), user:User=Depends(current_user)):
    rows=db.query(Workspace,Membership.role).join(Membership,Membership.workspace_id==Workspace.id).filter(Membership.user_id==user.id).all()
    return [{"id":w.id,"name":w.name,"kind":w.kind,"role":role} for w,role in rows]

@app.post("/api/workspaces")
def create_workspace(data:WorkspaceIn,db:Session=Depends(get_db),user:User=Depends(current_user)):
    ws=Workspace(name=data.name.strip(),kind="team",owner_id=user.id);db.add(ws);db.flush();db.add(Membership(workspace_id=ws.id,user_id=user.id,role="owner"));db.commit()
    return {"id":ws.id,"name":ws.name,"kind":ws.kind,"role":"owner"}

@app.post("/api/workspaces/invite")
def invite(data:InviteIn,db:Session=Depends(get_db),user:User=Depends(current_user)):
    membership=require_membership(data.workspace_id,user,db)
    if membership.role not in ("owner","admin"): raise HTTPException(403,"Only workspace owners or admins can invite members")
    target=db.query(User).filter_by(email=data.email.lower()).first()
    if not target: raise HTTPException(404,"That user must register before being invited")
    if db.query(Membership).filter_by(workspace_id=data.workspace_id,user_id=target.id).first(): raise HTTPException(409,"Already a member")
    role=data.role if data.role in ("member","admin") else "member"
    db.add(Membership(workspace_id=data.workspace_id,user_id=target.id,role=role));db.commit();return {"status":"invited","email":target.email,"role":role}

@app.get("/api/workspaces/{workspace_id}/members")
def members(workspace_id:int,db:Session=Depends(get_db),user:User=Depends(current_user)):
    require_membership(workspace_id,user,db)
    rows=db.query(User.id,User.email,User.full_name,Membership.role).join(Membership,Membership.user_id==User.id).filter(Membership.workspace_id==workspace_id).all()
    return [{"id":r.id,"email":r.email,"full_name":r.full_name,"role":r.role} for r in rows]

def log(db,user,workspace_id,action,detail=""):
    db.add(Activity(workspace_id=workspace_id,user_id=user.id,action=action,detail=detail))

def store_chunks(db, memory):
    db.query(Chunk).filter_by(memory_id=memory.id).delete()
    for i,part in enumerate(split_text(memory.content)):
        try: vector=embed_text(part)
        except Exception: vector=None
        db.add(Chunk(workspace_id=memory.workspace_id,memory_id=memory.id,chunk_index=i,content=part,embedding=vector))

@app.get("/api/memories")
def list_memories(workspace_id:int, q:str="", db:Session=Depends(get_db), user:User=Depends(current_user)):
    require_membership(workspace_id,user,db);query=db.query(Memory).filter(Memory.workspace_id==workspace_id)
    if q: query=query.filter(or_(Memory.title.ilike(f"%{q}%"),Memory.content.ilike(f"%{q}%"),Memory.tags.ilike(f"%{q}%")))
    rows=query.order_by(Memory.updated_at.desc()).limit(200).all()
    return [memory_dict(m) for m in rows]

def memory_dict(m):
    return {"id":m.id,"workspace_id":m.workspace_id,"title":m.title,"content":m.content,"tags":[x for x in m.tags.split(",") if x],"source_type":m.source_type,"source_name":m.source_name,"created_at":m.created_at.isoformat(),"updated_at":m.updated_at.isoformat()}

@app.post("/api/memories")
def create_memory(data:MemoryIn,db:Session=Depends(get_db),user:User=Depends(current_user)):
    require_membership(data.workspace_id,user,db)
    m=Memory(workspace_id=data.workspace_id,created_by=user.id,title=data.title.strip(),content=data.content.strip(),tags=",".join(data.tags),source_type="note");db.add(m);db.flush();store_chunks(db,m);log(db,user,m.workspace_id,"memory.created",m.title);db.commit();return memory_dict(m)

@app.put("/api/memories/{memory_id}")
def update_memory(memory_id:int,data:MemoryUpdate,db:Session=Depends(get_db),user:User=Depends(current_user)):
    m=db.get(Memory,memory_id)
    if not m: raise HTTPException(404,"Memory not found")
    require_membership(m.workspace_id,user,db)
    if data.title is not None:m.title=data.title.strip()
    if data.content is not None:m.content=data.content.strip()
    if data.tags is not None:m.tags=",".join(data.tags)
    store_chunks(db,m);log(db,user,m.workspace_id,"memory.updated",m.title);db.commit();return memory_dict(m)

@app.delete("/api/memories/{memory_id}")
def delete_memory(memory_id:int,db:Session=Depends(get_db),user:User=Depends(current_user)):
    m=db.get(Memory,memory_id)
    if not m: raise HTTPException(404,"Memory not found")
    require_membership(m.workspace_id,user,db);log(db,user,m.workspace_id,"memory.deleted",m.title);db.delete(m);db.commit();return {"deleted":True}

@app.post("/api/documents/upload")
async def upload_document(workspace_id:int,file:UploadFile=File(...),db:Session=Depends(get_db),user:User=Depends(current_user)):
    require_membership(workspace_id,user,db)
    raw=await file.read(settings.max_upload_mb*1024*1024+1)
    if len(raw)>settings.max_upload_mb*1024*1024: raise HTTPException(413,f"File exceeds {settings.max_upload_mb} MB")
    suffix=Path(file.filename or "").suffix.lower(); text_content=""
    try:
        if suffix==".pdf":
            import fitz
            doc=fitz.open(stream=raw,filetype="pdf");text_content="\n".join(page.get_text() for page in doc)
        elif suffix==".docx":
            from docx import Document as DocxDocument
            doc=DocxDocument(BytesIO(raw));text_content="\n".join(p.text for p in doc.paragraphs)
        elif suffix in (".txt",".md",".csv"):text_content=raw.decode("utf-8-sig",errors="replace")
        else: raise HTTPException(415,"Supported files: PDF, DOCX, TXT, MD and CSV")
    except HTTPException: raise
    except Exception as exc: raise HTTPException(400,f"Could not extract document text: {type(exc).__name__}")
    if not text_content.strip(): raise HTTPException(422,"No extractable text found in this document")
    m=Memory(workspace_id=workspace_id,created_by=user.id,title=Path(file.filename or "Document").stem,content=text_content[:200000],tags="document,upload",source_type="document",source_name=file.filename or "document");db.add(m);db.flush();store_chunks(db,m);log(db,user,workspace_id,"document.uploaded",m.source_name);db.commit()
    return {"memory":memory_dict(m),"chunks":len(split_text(text_content[:200000]))}

@app.post("/api/recall")
async def recall(data:RecallIn,db:Session=Depends(get_db),user:User=Depends(current_user)):
    require_membership(data.workspace_id,user,db)
    ranked=[]
    try:
        qv=embed_text(data.question)
        matches=db.query(Chunk, Chunk.embedding.cosine_distance(qv).label("distance")).filter(
            Chunk.workspace_id==data.workspace_id, Chunk.embedding.is_not(None)
        ).order_by(Chunk.embedding.cosine_distance(qv)).limit(6).all()
        ranked=[(1.0-float(distance), ch) for ch,distance in matches]
    except Exception:
        # If embeddings are unavailable, use a workspace-scoped keyword fallback.
        ranked=[]
        for ch in db.query(Chunk).filter_by(workspace_id=data.workspace_id).all():
            words=set(data.question.lower().split())
            score=sum(1 for w in words if len(w)>2 and w in ch.content.lower())
            if score: ranked.append((float(score),ch))
        ranked.sort(key=lambda x:x[0],reverse=True)
    chosen=ranked[:6]
    if not chosen: return {"answer":"I couldn't find relevant information in this workspace yet. Add notes or upload documents, then ask again.","sources":[],"model":settings.ollama_model}
    ids=list({ch.memory_id for _,ch in chosen});mems={m.id:m for m in db.query(Memory).filter(Memory.id.in_(ids),Memory.workspace_id==data.workspace_id).all()}
    context="\n\n".join(f"[Source {i+1}: {mems[ch.memory_id].title}]\n{ch.content}" for i,(_,ch) in enumerate(chosen) if ch.memory_id in mems)
    answer=await generate_answer(data.question,context)
    sources=[{"memory_id":ch.memory_id,"title":mems[ch.memory_id].title,"excerpt":ch.content[:300],"score":round(float(score),3)} for score,ch in chosen if ch.memory_id in mems]
    log(db,user,data.workspace_id,"recall.queried",data.question[:200]);db.commit()
    return {"answer":answer,"sources":sources,"model":settings.ollama_model}

@app.get("/api/activity")
def activity(workspace_id:int,db:Session=Depends(get_db),user:User=Depends(current_user)):
    require_membership(workspace_id,user,db);rows=db.query(Activity,User.full_name).join(User,User.id==Activity.user_id).filter(Activity.workspace_id==workspace_id).order_by(Activity.created_at.desc()).limit(100).all()
    return [{"id":a.id,"action":a.action,"detail":a.detail,"user":name,"created_at":a.created_at.isoformat()} for a,name in rows]

@app.get("/api/graph")
def graph(workspace_id:int,db:Session=Depends(get_db),user:User=Depends(current_user)):
    require_membership(workspace_id,user,db);mems=db.query(Memory).filter_by(workspace_id=workspace_id).order_by(Memory.created_at.desc()).limit(100).all()
    nodes=[{"id":str(m.id),"label":m.title,"type":m.source_type} for m in mems];edges=[]
    # Transparent tag-based links: nodes share an edge when they share at least one tag.
    tag_map={}
    for m in mems:
        for tag in [t.strip().lower() for t in m.tags.split(",") if t.strip()]:tag_map.setdefault(tag,[]).append(m.id)
    seen=set()
    for tag,ids in tag_map.items():
        for i,a in enumerate(ids):
            for b in ids[i+1:]:
                pair=tuple(sorted((a,b)))
                if pair not in seen:edges.append({"source":str(pair[0]),"target":str(pair[1]),"label":tag});seen.add(pair)
    return {"nodes":nodes,"edges":edges}

@app.get("/api/export/{workspace_id}")
def export_workspace(workspace_id:int,format:str="json",db:Session=Depends(get_db),user:User=Depends(current_user)):
    require_membership(workspace_id,user,db);rows=db.query(Memory).filter_by(workspace_id=workspace_id).order_by(Memory.created_at.asc()).all()
    if format=="csv":
        out=BytesIO();import io
        s=io.StringIO();w=csv.writer(s);w.writerow(["title","content","tags","source_type","created_at"])
        for m in rows:w.writerow([m.title,m.content,m.tags,m.source_type,m.created_at.isoformat()])
        return StreamingResponse(iter([s.getvalue().encode()]),media_type="text/csv",headers={"Content-Disposition":"attachment; filename=mindvault-export.csv"})
    payload=[memory_dict(m) for m in rows]
    return StreamingResponse(iter([json.dumps(payload,ensure_ascii=False).encode()]),media_type="application/json",headers={"Content-Disposition":"attachment; filename=mindvault-export.json"})
