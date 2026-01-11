# Production Deployment Guide

This guide walks you through deploying the Candidate Engagement RAG Chatbot to production on AWS EC2 with HTTPS/SSL.

## Table of Contents

1. [Prerequisites](#prerequisites)
2. [Server Setup](#server-setup)
3. [Database Setup](#database-setup)
4. [Application Deployment](#application-deployment)
5. [SSL Certificate Setup](#ssl-certificate-setup)
6. [WhatsApp Integration](#whatsapp-integration)
7. [Document Ingestion](#document-ingestion)
8. [Monitoring & Maintenance](#monitoring--maintenance)
9. [Troubleshooting](#troubleshooting)

---

## Prerequisites

### Required Accounts & API Keys

| Service | Purpose | Get API Key |
|---------|---------|-------------|
| **Anthropic** | Claude LLM for chat | [console.anthropic.com](https://console.anthropic.com) |
| **Voyage AI** | Text embeddings for RAG | [voyageai.com](https://www.voyageai.com) |
| **Twilio** | WhatsApp Business API | [twilio.com/console](https://www.twilio.com/console) |
| **AWS** | S3 for document storage | [aws.amazon.com](https://aws.amazon.com) |

### Server Requirements

- **OS**: Ubuntu 22.04 LTS (recommended)
- **CPU**: 2+ vCPUs
- **RAM**: 4GB minimum (8GB recommended)
- **Storage**: 20GB+ SSD
- **Ports**: 80, 443, 22 open

---

## Server Setup

### 1. Connect to Your EC2 Instance

```bash
ssh -i your-key.pem ubuntu@your-ec2-ip
```

### 2. Update System & Install Docker

```bash
# Update packages
sudo apt update && sudo apt upgrade -y

# Install Docker
curl -fsSL https://get.docker.com -o get-docker.sh
sudo sh get-docker.sh

# Add user to docker group
sudo usermod -aG docker $USER

# Install Docker Compose
sudo curl -L "https://github.com/docker/compose/releases/latest/download/docker-compose-$(uname -s)-$(uname -m)" -o /usr/local/bin/docker-compose
sudo chmod +x /usr/local/bin/docker-compose

# Install make
sudo apt install make -y

# Log out and back in for group changes
exit
```

### 3. Clone the Repository

```bash
ssh -i your-key.pem ubuntu@your-ec2-ip

cd ~
git clone https://github.com/YOUR_USERNAME/candidate-engagement-chatbot.git
cd candidate-engagement-chatbot
```

---

## Database Setup

### 1. Connect to Your PostgreSQL Database

Your existing TurboHire database should be accessible. Test the connection:

```bash
psql -h your-db-host -U your-username -d turbohire
```

### 2. Enable pgvector Extension

```sql
-- Run in PostgreSQL
CREATE EXTENSION IF NOT EXISTS vector;
```

### 3. Run Database Migrations

```bash
# From your EC2 instance
psql -h your-db-host -U your-username -d turbohire -f backend/scripts/create_tables.sql
```

This creates the following new tables:
- `candidates_auth` - OTP authentication
- `chat_sessions` - Chat session management
- `chat_messages` - Chat history
- `document_uploads` - Uploaded document metadata
- `exit_surveys` - Survey responses
- `document_embeddings` - RAG vector store
- `job_embeddings` - Job search vectors

---

## Application Deployment

### 1. Configure Environment Variables

```bash
cd ~/candidate-engagement-chatbot

# Copy example environment file
cp .env.example .env

# Edit with your values
nano .env
```

Fill in all required values:

```env
# Database
DATABASE_URL=postgresql://username:password@your-db-host:5432/turbohire

# Anthropic (Claude)
ANTHROPIC_API_KEY=sk-ant-your-key-here

# Voyage AI
VOYAGE_API_KEY=your-voyage-key-here

# AWS S3
AWS_ACCESS_KEY_ID=your-access-key
AWS_SECRET_ACCESS_KEY=your-secret-key
AWS_REGION=us-east-1
S3_BUCKET_NAME=your-bucket-name

# Twilio
TWILIO_ACCOUNT_SID=ACxxxxxxxxxxxxxxxxx
TWILIO_AUTH_TOKEN=your-auth-token
TWILIO_WHATSAPP_NUMBER=whatsapp:+14155238886

# Security (generate a random string)
SECRET_KEY=$(openssl rand -hex 32)

# Domain
DOMAIN_NAME=chatbot.yourdomain.com
```

### 2. Create S3 Bucket for Documents

```bash
aws s3 mb s3://your-bucket-name --region us-east-1

# Set bucket policy for private access
aws s3api put-public-access-block \
    --bucket your-bucket-name \
    --public-access-block-configuration \
    "BlockPublicAcls=true,IgnorePublicAcls=true,BlockPublicPolicy=true,RestrictPublicBuckets=true"
```

### 3. Build and Start (Without SSL first)

```bash
# Build all containers
make prod-build

# Check status
make ps

# View logs
make logs
```

### 4. Verify Application is Running

```bash
# Check health endpoints
curl http://localhost:8000/health
curl http://localhost:3000/health
```

---

## SSL Certificate Setup

### 1. Configure DNS

Point your domain to your EC2 instance's public IP:

```
Type: A
Name: chatbot (or your subdomain)
Value: YOUR_EC2_PUBLIC_IP
TTL: 300
```

Wait for DNS propagation (check with `dig chatbot.yourdomain.com`).

### 2. Initialize Let's Encrypt Certificates

```bash
# Test with staging certificates first (optional but recommended)
make ssl-staging DOMAIN=chatbot.yourdomain.com EMAIL=admin@yourdomain.com

# If staging works, get real certificates
make ssl-init DOMAIN=chatbot.yourdomain.com EMAIL=admin@yourdomain.com
```

### 3. Start Production with SSL

```bash
make ssl-build
```

### 4. Verify HTTPS

```bash
# Check certificate
make ssl-check DOMAIN=chatbot.yourdomain.com

# Or use curl
curl -I https://chatbot.yourdomain.com/health
```

### 5. Set Up Auto-Renewal

```bash
# View cron command
make ssl-cron

# Add to crontab
crontab -e

# Add this line:
0 0 1,15 * * cd /home/ubuntu/candidate-engagement-chatbot && ./scripts/renew-ssl.sh >> /var/log/ssl-renewal.log 2>&1
```

---

## WhatsApp Integration

### 1. Set Up Twilio WhatsApp Sandbox (Development)

1. Go to [Twilio Console](https://www.twilio.com/console/sms/whatsapp/sandbox)
2. Follow sandbox setup instructions
3. Note your WhatsApp sandbox number

### 2. Configure Webhook URL

In Twilio Console → Messaging → WhatsApp Sandbox:

```
When a message comes in: https://chatbot.yourdomain.com/api/v1/whatsapp/webhook
HTTP Method: POST
```

### 3. Test WhatsApp Integration

1. Send "join <your-sandbox-code>" to Twilio sandbox number
2. Send a test message like "What is my application status?"

### 4. Production WhatsApp (Business API)

For production, apply for WhatsApp Business API:
1. Apply at [Twilio WhatsApp](https://www.twilio.com/whatsapp)
2. Complete Facebook Business verification
3. Update webhook URL in Twilio console

---

## Document Ingestion

### 1. Prepare Policy Documents

Collect all HR policy PDFs:
- Company policies
- Benefits information
- Onboarding guides
- Offer letter templates

### 2. Upload Documents to Server

```bash
# Create documents directory
mkdir -p ~/candidate-engagement-chatbot/documents

# Upload files (from your local machine)
scp -i your-key.pem ./policies/*.pdf ubuntu@your-ec2-ip:~/candidate-engagement-chatbot/documents/
```

### 3. Run Document Ingestion

```bash
cd ~/candidate-engagement-chatbot

# Ingest all PDFs
docker-compose exec backend python scripts/ingest_documents.py --docs-dir /app/documents

# Or ingest a single document
docker-compose exec backend python scripts/ingest_documents.py --single-doc /app/documents/policy.pdf --doc-type policy
```

### 4. Sync Job Listings

```bash
docker-compose exec backend python scripts/ingest_documents.py --sync-jobs
```

---

## Monitoring & Maintenance

### Health Checks

```bash
# Check all services
make health

# View container status
make ps

# View logs
make logs
make logs-backend
make logs-frontend
```

### Common Operations

```bash
# Restart a service
make restart-backend
make restart-frontend

# View backend shell
make shell-backend

# View Redis data
make shell-redis

# Stop all services
make ssl-stop

# Clean up (removes all data!)
make clean
```

### Log Management

```bash
# View nginx access logs
docker-compose exec nginx tail -f /var/log/nginx/access.log

# View nginx error logs
docker-compose exec nginx tail -f /var/log/nginx/error.log
```

### Backup

```bash
# Backup chat history and surveys
pg_dump -h your-db-host -U username -d turbohire \
    -t chat_sessions -t chat_messages -t exit_surveys -t document_uploads \
    > backup_$(date +%Y%m%d).sql
```

---

## Troubleshooting

### Container Won't Start

```bash
# Check logs
docker-compose logs backend

# Common issues:
# - DATABASE_URL incorrect
# - API keys missing in .env
# - Port already in use
```

### SSL Certificate Issues

```bash
# Check certificate status
make ssl-check DOMAIN=your-domain.com

# Force renewal
docker-compose run --rm certbot renew --force-renewal
docker-compose exec nginx nginx -s reload
```

### Database Connection Failed

```bash
# Test connection from container
docker-compose exec backend python -c "
from app.models.database import engine
with engine.connect() as conn:
    print('Connected!')
"
```

### WhatsApp Webhook Not Working

1. Check webhook URL is correct in Twilio
2. Verify SSL certificate is valid
3. Check nginx logs for incoming requests
4. Ensure Twilio signature validation is working

### High Memory Usage

```bash
# Check container stats
docker stats

# Limit container resources in docker-compose.prod.yml
```

---

## Security Checklist

- [ ] All API keys stored in `.env` (not committed to git)
- [ ] `.env` file has restricted permissions (`chmod 600 .env`)
- [ ] SSL/HTTPS enabled
- [ ] Database uses strong password
- [ ] S3 bucket is private
- [ ] Firewall configured (only 80, 443, 22 open)
- [ ] Regular security updates applied

---

## Architecture Diagram

```
                                    ┌─────────────────┐
                                    │   WhatsApp      │
                                    │   (Twilio)      │
                                    └────────┬────────┘
                                             │
┌─────────────────┐                          │
│   Web Browser   │                          │
└────────┬────────┘                          │
         │                                   │
         ▼                                   ▼
┌─────────────────────────────────────────────────────┐
│                    NGINX (SSL)                       │
│                   Port 80/443                        │
└─────────────────────────┬───────────────────────────┘
                          │
         ┌────────────────┼────────────────┐
         ▼                ▼                ▼
┌─────────────┐   ┌─────────────┐   ┌─────────────┐
│  Frontend   │   │   Backend   │   │    Redis    │
│   (React)   │   │  (FastAPI)  │   │   (Cache)   │
│  Port 3000  │   │  Port 8000  │   │  Port 6379  │
└─────────────┘   └──────┬──────┘   └─────────────┘
                         │
         ┌───────────────┼───────────────┐
         ▼               ▼               ▼
┌─────────────┐   ┌─────────────┐   ┌─────────────┐
│  PostgreSQL │   │   Claude    │   │   AWS S3    │
│  (TurboHire)│   │ (Anthropic) │   │ (Documents) │
└─────────────┘   └─────────────┘   └─────────────┘
```

---

## Support

For issues or questions:
1. Check the [Troubleshooting](#troubleshooting) section
2. Review container logs: `make logs`
3. Open an issue on GitHub

---

*Last updated: January 2026*
