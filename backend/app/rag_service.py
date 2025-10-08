from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session
from sqlalchemy import text

from .db import get_db
from .embeddings import get_embedding

router = APIRouter(prefix="/rag", tags=["rag"]) 

class SearchRequest(BaseModel):
    query: str
    limit: int | None = 5

@router.post("/search")
async def search_rag(request: SearchRequest, db: Session = Depends(get_db)):
    if not request.query or not request.query.strip():
        raise HTTPException(status_code=400, detail="query is required")

    try:
        embedding = get_embedding(request.query)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"failed to compute embedding: {e}")

    # Convert embedding list to a pgvector literal string like '[0.1,0.2,...]'
    try:
        embedding_literal = '[' + ','.join(str(float(v)) for v in embedding) + ']'
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"failed to prepare embedding: {e}")

    # Inline the embedding literal into the SQL and cast to vector so Postgres recognizes the type.
    sql_str = f"""
        SELECT id, title, abstract, source_type,
               1 - (embedding <=> '{embedding_literal}'::vector) AS similarity
        FROM academic_sources
        ORDER BY embedding <=> '{embedding_literal}'::vector
        LIMIT :limit
    """
    sql = text(sql_str)

    try:
        rows = db.execute(sql, {"limit": request.limit}).fetchall()
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"database query failed: {e}")

    results = [dict(r._mapping) for r in rows]
    return {"query": request.query, "count": len(results), "results": results}
