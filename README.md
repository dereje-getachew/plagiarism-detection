Academic Assignment Helper

Run the full stack with Docker Compose (Postgres + Redis + n8n + backend API).

Prerequisites
- Docker and Docker Compose (v2) installed

Quick start
1. Copy .env and set secrets
   cp .env .env.local
   Edit .env.local: set JWT_SECRET_KEY, GEMINI_API_KEY (optional), N8N_WEBHOOK_URL etc.

2. Build and start services
   docker compose up -d --build

3. Rebuild n8n after editing its Dockerfile (if you modified it):
   docker compose up -d --build n8n

API endpoints
- POST /auth/register
  - JSON body: {"email":"john@example.com","password":"secret123","full_name":"John Doe","student_id":"S123"}
  - Returns user_id

- POST /auth/login
  - JSON body: {"username":"john@example.com","password":"secret123"}
  - Returns access_token

- POST /upload
  - multipart/form-data; file field named "file"
  - Authorization: Bearer <token>
  - Triggers n8n webhook configured by N8N_WEBHOOK_URL

- GET /analysis/{assignment_id}
  - Authorization: Bearer <token>
  - Returns analysis result if available or status pending

- POST /analysis/{assignment_id}
  - Save analysis (used by n8n)
  - JSON payload fields: suggested_sources, plagiarism_score, flagged_sections, research_suggestions, citation_recommendations, confidence_score, extracted_text

- GET /sources?q=...&limit=5
  - Simple text search over academic_sources (placeholder)

RAG / embeddings
- Set GEMINI_API_KEY and GEMINI_EMBEDDINGS_URL in .env to use Google Gemini embeddings (optional). Without a provider the app falls back to deterministic vectors for local testing.

n8n notes
- Open n8n UI: http://localhost:5678 (use N8N_USER/N8N_PASS for basic auth if enabled)
- The webhook node must match N8N_WEBHOOK_URL and include a Respond to Webhook node or set the response mode appropriately.
- If using the Python Code node, ensure the n8n image includes Python and required pip packages (see n8n/Dockerfile).

Troubleshooting
- Check logs: docker compose logs -f backend
- Rebuild services when you change Dockerfiles: docker compose up -d --build

Development tips
- Mount backend source for live reload (docker-compose already mounts ./backend:/app)
- Use Postman or curl to test endpoints

License: MIT
