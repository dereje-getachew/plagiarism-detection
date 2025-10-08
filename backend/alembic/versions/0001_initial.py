"""initial

Revision ID: 0001_initial
Revises: 
Create Date: 2025-01-01 00:00:00.000000

"""
from alembic import op
import sqlalchemy as sa

revision = '0001_initial'
down_revision = None
branch_labels = None
depends_on = None

def upgrade():
    # Ensure vector extension
    op.execute("CREATE EXTENSION IF NOT EXISTS vector;")

    op.execute("""
    CREATE TABLE IF NOT EXISTS students (
      id SERIAL PRIMARY KEY,
      email TEXT UNIQUE NOT NULL,
      password_hash TEXT NOT NULL,
      full_name TEXT,
      student_id TEXT,
      created_at TIMESTAMP DEFAULT NOW()
    );
    """)

    op.execute("""
    CREATE TABLE IF NOT EXISTS assignments (
      id SERIAL PRIMARY KEY,
      student_id INTEGER REFERENCES students(id) ON DELETE CASCADE,
      filename TEXT,
      original_text TEXT,
      topic TEXT,
      academic_level TEXT,
      word_count INTEGER,
      uploaded_at TIMESTAMP DEFAULT NOW()
    );
    """)

    op.execute("""
    CREATE TABLE IF NOT EXISTS analysis_results (
      id SERIAL PRIMARY KEY,
      assignment_id INTEGER REFERENCES assignments(id) ON DELETE CASCADE,
      suggested_sources JSONB,
      plagiarism_score FLOAT,
      flagged_sections JSONB,
      research_suggestions TEXT,
      citation_recommendations TEXT,
      confidence_score FLOAT,
      analyzed_at TIMESTAMP DEFAULT NOW()
    );
    """)

    op.execute("""
    CREATE TABLE IF NOT EXISTS academic_sources (
      id SERIAL PRIMARY KEY,
      title TEXT,
      authors TEXT,
      publication_year INTEGER,
      abstract TEXT,
      full_text TEXT,
      source_type TEXT,
      embedding VECTOR(1536)
    );
    """)

def downgrade():
    op.execute("DROP TABLE IF EXISTS analysis_results CASCADE;")
    op.execute("DROP TABLE IF EXISTS assignments CASCADE;")
    op.execute("DROP TABLE IF EXISTS academic_sources CASCADE;")
    op.execute("DROP TABLE IF EXISTS students CASCADE;")
