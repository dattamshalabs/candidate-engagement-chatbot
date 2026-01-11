# Candidate Engagement RAG Chatbot

An AI-powered chatbot for HR/recruitment candidate engagement with dual interfaces (WhatsApp + Web) built with FastAPI, React, and Claude AI.

## Features

- **Application Status Tracking** - Candidates can check their application, interview, and offer status
- **Job Search** - Semantic search for open positions using AI
- **Policy Q&A** - RAG-powered answers about company policies, benefits, and onboarding
- **Document Upload** - Secure document submission for offered candidates (via AWS S3)
- **Exit Surveys** - Collect feedback from candidates
- **Dual Interface** - WhatsApp (via Twilio) and Web portal

## Tech Stack

| Component | Technology |
|-----------|------------|
| Backend | FastAPI (Python) |
| Frontend | React + TypeScript + Tailwind |
| LLM | Claude (Anthropic) |
| Embeddings | Voyage AI |
| Vector Store | PostgreSQL + pgvector |
| WhatsApp | Twilio API |
| Document Storage | AWS S3 |
| Deployment | Docker + Nginx |

## Quick Start

### Prerequisites

- Docker & Docker Compose
- PostgreSQL with pgvector extension
- API keys: Anthropic, Voyage AI, Twilio, AWS

### Development

```bash
# Clone repository
git clone https://github.com/YOUR_USERNAME/candidate-engagement-chatbot.git
cd candidate-engagement-chatbot

# Configure environment
cp .env.example .env
# Edit .env with your credentials

# Start development environment
make dev-build

# Access:
# - Frontend: http://localhost:3000
# - Backend API: http://localhost:8000
# - API Docs: http://localhost:8000/docs
```

### Production with SSL

```bash
# Configure environment
cp .env.example .env
nano .env  # Add your credentials

# Run database migrations
psql -h your-db-host -U username -d turbohire -f backend/scripts/create_tables.sql

# Initialize SSL certificates
make ssl-init DOMAIN=chatbot.yourdomain.com EMAIL=admin@yourdomain.com

# Start production
make ssl-build
```

## Project Structure

```
candidate-engagement-chatbot/
├── backend/
│   ├── app/
│   │   ├── api/           # API endpoints
│   │   ├── core/          # Configuration
│   │   ├── models/        # Database models
│   │   ├── schemas/       # Pydantic schemas
│   │   └── services/      # Business logic
│   ├── scripts/           # Utility scripts
│   ├── Dockerfile
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── components/    # React components
│   │   ├── pages/         # Page components
│   │   ├── services/      # API client
│   │   └── store/         # State management
│   ├── Dockerfile
│   └── package.json
├── nginx/                 # Nginx configuration
├── scripts/               # Deployment scripts
├── docs/                  # Documentation
├── docker-compose.yml
├── docker-compose.ssl.yml
└── Makefile
```

## API Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/v1/auth/request-otp` | POST | Request OTP for login |
| `/api/v1/auth/verify-otp` | POST | Verify OTP and get session |
| `/api/v1/chat/message` | POST | Send message to chatbot |
| `/api/v1/status/application` | GET | Get application status |
| `/api/v1/status/interviews` | GET | Get interview history |
| `/api/v1/jobs/search` | POST | Search jobs semantically |
| `/api/v1/documents/upload` | POST | Upload document |
| `/api/v1/survey/{type}` | GET/POST | Survey operations |
| `/api/v1/whatsapp/webhook` | POST | Twilio webhook |

## Make Commands

```bash
make help          # Show all commands

# Development
make dev           # Start dev environment
make dev-build     # Build and start dev

# Production
make prod          # Start production
make prod-build    # Build and start production

# SSL Production
make ssl-init DOMAIN=... EMAIL=...  # Initialize SSL
make ssl           # Start with SSL
make ssl-renew     # Renew certificates

# Utilities
make logs          # View logs
make health        # Check health
make shell-backend # Backend shell
```

## Database Schema

### Existing Tables (TurboHire)
- `turbohire_applicant_data`
- `turbohire_jobs_data`
- `turbohire_interview_data`
- `turbohire_offerdata`

### New Tables (Created by this app)
- `candidates_auth` - OTP authentication
- `chat_sessions` - Session management
- `chat_messages` - Chat history
- `document_uploads` - Document metadata
- `exit_surveys` - Survey responses
- `document_embeddings` - RAG vectors
- `job_embeddings` - Job search vectors

## Document Ingestion

```bash
# Ingest policy PDFs for RAG
python scripts/ingest_documents.py --docs-dir /path/to/pdfs

# Sync jobs for semantic search
python scripts/ingest_documents.py --sync-jobs
```

## WhatsApp Setup

1. Create Twilio account and enable WhatsApp sandbox
2. Set webhook URL: `https://yourdomain.com/api/v1/whatsapp/webhook`
3. Configure credentials in `.env`

## Documentation

- [Production Deployment Guide](docs/DEPLOYMENT.md)

## Security

- All credentials stored in `.env` (never commit!)
- OTP-based authentication
- HTTPS/SSL encryption
- Private S3 bucket for documents
- Rate limiting on API endpoints

## License

MIT

---

Built with Claude AI by Anthropic
