.PHONY: help build dev prod stop logs clean migrate ingest ssl ssl-init ssl-renew

# Default target
help:
	@echo "Candidate Engagement Chatbot - Docker Commands"
	@echo ""
	@echo "Development:"
	@echo "  make dev          - Start development environment"
	@echo "  make dev-build    - Build and start development environment"
	@echo "  make dev-logs     - View development logs"
	@echo ""
	@echo "Production:"
	@echo "  make prod         - Start production environment"
	@echo "  make prod-build   - Build and start production environment"
	@echo "  make prod-logs    - View production logs"
	@echo ""
	@echo "Production with SSL:"
	@echo "  make ssl-init DOMAIN=example.com EMAIL=admin@example.com"
	@echo "                    - Initialize Let's Encrypt SSL certificates"
	@echo "  make ssl          - Start production with SSL"
	@echo "  make ssl-build    - Build and start production with SSL"
	@echo "  make ssl-renew    - Renew SSL certificates"
	@echo "  make ssl-staging DOMAIN=example.com EMAIL=admin@example.com"
	@echo "                    - Test SSL setup with staging certificates"
	@echo ""
	@echo "Database:"
	@echo "  make migrate      - Run database migrations"
	@echo "  make ingest       - Ingest documents for RAG"
	@echo ""
	@echo "Utilities:"
	@echo "  make stop         - Stop all containers"
	@echo "  make clean        - Remove all containers and volumes"
	@echo "  make logs         - View all logs"
	@echo "  make shell-backend - Open shell in backend container"
	@echo "  make shell-frontend - Open shell in frontend container"

# Development
dev:
	docker-compose -f docker-compose.yml -f docker-compose.dev.yml up

dev-build:
	docker-compose -f docker-compose.yml -f docker-compose.dev.yml up --build

dev-logs:
	docker-compose -f docker-compose.yml -f docker-compose.dev.yml logs -f

# Production
prod:
	docker-compose -f docker-compose.yml -f docker-compose.prod.yml up -d

prod-build:
	docker-compose -f docker-compose.yml -f docker-compose.prod.yml up -d --build

prod-logs:
	docker-compose -f docker-compose.yml -f docker-compose.prod.yml logs -f

# Stop and clean
stop:
	docker-compose down

clean:
	docker-compose down -v --rmi local
	docker system prune -f

# Logs
logs:
	docker-compose logs -f

logs-backend:
	docker-compose logs -f backend

logs-frontend:
	docker-compose logs -f frontend

# Database operations
migrate:
	docker-compose exec backend python -c "from app.models.database import engine, Base; Base.metadata.create_all(bind=engine)"

migrate-sql:
	@echo "Run this command manually with your database credentials:"
	@echo "psql -h YOUR_HOST -U YOUR_USER -d turbohire -f backend/scripts/create_tables.sql"

# Document ingestion
ingest:
	docker-compose exec backend python scripts/ingest_documents.py --docs-dir /app/documents

ingest-local:
	cd backend && python scripts/ingest_documents.py --docs-dir $(DOCS_PATH)

# Shell access
shell-backend:
	docker-compose exec backend /bin/sh

shell-frontend:
	docker-compose exec frontend /bin/sh

shell-redis:
	docker-compose exec redis redis-cli

# Health checks
health:
	@echo "Backend:"
	@curl -s http://localhost:8000/health | python -m json.tool || echo "Backend not running"
	@echo "\nFrontend:"
	@curl -s http://localhost:3000/health || echo "Frontend not running"
	@echo "\nNginx:"
	@curl -s http://localhost:80/health || echo "Nginx not running"

# Build individual services
build-backend:
	docker-compose build backend

build-frontend:
	docker-compose build frontend

# Restart individual services
restart-backend:
	docker-compose restart backend

restart-frontend:
	docker-compose restart frontend

# View running containers
ps:
	docker-compose ps

# ============================================
# SSL / HTTPS Production Commands
# ============================================

# Initialize SSL certificates (first time setup)
ssl-init:
ifndef DOMAIN
	$(error DOMAIN is required. Usage: make ssl-init DOMAIN=example.com EMAIL=admin@example.com)
endif
ifndef EMAIL
	$(error EMAIL is required. Usage: make ssl-init DOMAIN=example.com EMAIL=admin@example.com)
endif
	@chmod +x scripts/init-letsencrypt.sh
	@./scripts/init-letsencrypt.sh $(DOMAIN) $(EMAIL)

# Initialize with staging certificates (for testing)
ssl-staging:
ifndef DOMAIN
	$(error DOMAIN is required. Usage: make ssl-staging DOMAIN=example.com EMAIL=admin@example.com)
endif
ifndef EMAIL
	$(error EMAIL is required. Usage: make ssl-staging DOMAIN=example.com EMAIL=admin@example.com)
endif
	@chmod +x scripts/init-letsencrypt.sh
	@./scripts/init-letsencrypt.sh $(DOMAIN) $(EMAIL) --staging

# Start production with SSL
ssl:
	docker-compose -f docker-compose.yml -f docker-compose.ssl.yml up -d

# Build and start production with SSL
ssl-build:
	docker-compose -f docker-compose.yml -f docker-compose.ssl.yml up -d --build

# View SSL logs
ssl-logs:
	docker-compose -f docker-compose.yml -f docker-compose.ssl.yml logs -f

# Renew SSL certificates
ssl-renew:
	@chmod +x scripts/renew-ssl.sh
	@./scripts/renew-ssl.sh

# Check SSL certificate status
ssl-check:
ifndef DOMAIN
	$(error DOMAIN is required. Usage: make ssl-check DOMAIN=example.com)
endif
	@echo "Checking SSL certificate for $(DOMAIN)..."
	@openssl s_client -connect $(DOMAIN):443 -servername $(DOMAIN) 2>/dev/null | openssl x509 -noout -dates

# Stop SSL production
ssl-stop:
	docker-compose -f docker-compose.yml -f docker-compose.ssl.yml down

# Setup cron for auto-renewal
ssl-cron:
	@echo "Add the following line to your crontab (crontab -e):"
	@echo ""
	@echo "0 0 1,15 * * cd $(shell pwd) && ./scripts/renew-ssl.sh >> /var/log/ssl-renewal.log 2>&1"
	@echo ""
	@echo "This will check for renewal twice a month at midnight."
