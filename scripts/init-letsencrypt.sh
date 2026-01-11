#!/bin/bash

# ============================================
# Let's Encrypt SSL Certificate Setup Script
# ============================================
# This script initializes SSL certificates for the Candidate Engagement Chatbot
#
# Usage:
#   ./scripts/init-letsencrypt.sh yourdomain.com email@example.com
#   ./scripts/init-letsencrypt.sh yourdomain.com email@example.com --staging  (for testing)
#
# Prerequisites:
#   - Docker and Docker Compose installed
#   - Domain pointing to this server's IP
#   - Ports 80 and 443 open

set -e

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Configuration
DOMAIN=$1
EMAIL=$2
STAGING=${3:-""}
RSA_KEY_SIZE=4096
DATA_PATH="./certbot"

# Validate arguments
if [ -z "$DOMAIN" ] || [ -z "$EMAIL" ]; then
    echo -e "${RED}Error: Missing arguments${NC}"
    echo ""
    echo "Usage: $0 <domain> <email> [--staging]"
    echo ""
    echo "Examples:"
    echo "  $0 chatbot.example.com admin@example.com"
    echo "  $0 chatbot.example.com admin@example.com --staging"
    exit 1
fi

echo -e "${GREEN}============================================${NC}"
echo -e "${GREEN}Let's Encrypt SSL Setup${NC}"
echo -e "${GREEN}============================================${NC}"
echo ""
echo "Domain: $DOMAIN"
echo "Email: $EMAIL"
echo "Staging: ${STAGING:-no}"
echo ""

# Check if certificates already exist
if [ -d "$DATA_PATH/conf/live/$DOMAIN" ]; then
    echo -e "${YELLOW}Existing certificates found for $DOMAIN${NC}"
    read -p "Do you want to replace them? (y/N) " decision
    if [ "$decision" != "Y" ] && [ "$decision" != "y" ]; then
        echo "Keeping existing certificates."
        exit 0
    fi
fi

# Create required directories
echo -e "${GREEN}Creating directories...${NC}"
mkdir -p "$DATA_PATH/conf"
mkdir -p "$DATA_PATH/www"

# Download recommended TLS parameters
if [ ! -e "$DATA_PATH/conf/options-ssl-nginx.conf" ]; then
    echo -e "${GREEN}Downloading recommended TLS parameters...${NC}"
    curl -s https://raw.githubusercontent.com/certbot/certbot/master/certbot-nginx/certbot_nginx/_internal/tls_configs/options-ssl-nginx.conf > "$DATA_PATH/conf/options-ssl-nginx.conf"
fi

if [ ! -e "$DATA_PATH/conf/ssl-dhparams.pem" ]; then
    echo -e "${GREEN}Downloading DH parameters...${NC}"
    curl -s https://raw.githubusercontent.com/certbot/certbot/master/certbot/certbot/ssl-dhparams.pem > "$DATA_PATH/conf/ssl-dhparams.pem"
fi

# Create dummy certificate for nginx to start
echo -e "${GREEN}Creating dummy certificate for $DOMAIN...${NC}"
CERT_PATH="$DATA_PATH/conf/live/$DOMAIN"
mkdir -p "$CERT_PATH"

docker run --rm \
    -v "$(pwd)/$DATA_PATH/conf:/etc/letsencrypt" \
    certbot/certbot \
    certonly --standalone \
    --register-unsafely-without-email \
    --agree-tos \
    --force-renewal \
    -d "$DOMAIN" \
    --dry-run 2>/dev/null || true

# Generate self-signed certificate temporarily
openssl req -x509 -nodes -newkey rsa:$RSA_KEY_SIZE -days 1 \
    -keyout "$CERT_PATH/privkey.pem" \
    -out "$CERT_PATH/fullchain.pem" \
    -subj "/CN=$DOMAIN" 2>/dev/null

# Create chain.pem (copy of fullchain for OCSP)
cp "$CERT_PATH/fullchain.pem" "$CERT_PATH/chain.pem"

echo -e "${GREEN}Dummy certificate created${NC}"

# Update .env with domain
if [ -f ".env" ]; then
    if grep -q "DOMAIN_NAME=" .env; then
        sed -i.bak "s/DOMAIN_NAME=.*/DOMAIN_NAME=$DOMAIN/" .env
    else
        echo "DOMAIN_NAME=$DOMAIN" >> .env
    fi
else
    echo "DOMAIN_NAME=$DOMAIN" > .env
fi

# Start nginx with dummy certificate
echo -e "${GREEN}Starting nginx...${NC}"
docker-compose -f docker-compose.yml -f docker-compose.ssl.yml up -d nginx

# Wait for nginx to be ready
echo "Waiting for nginx to start..."
sleep 5

# Delete dummy certificate
echo -e "${GREEN}Deleting dummy certificate...${NC}"
rm -rf "$CERT_PATH"

# Request real certificate
echo -e "${GREEN}Requesting Let's Encrypt certificate for $DOMAIN...${NC}"

# Set staging flag if requested
STAGING_ARG=""
if [ "$STAGING" == "--staging" ]; then
    STAGING_ARG="--staging"
    echo -e "${YELLOW}Using staging environment (certificates won't be trusted)${NC}"
fi

docker run --rm \
    -v "$(pwd)/$DATA_PATH/conf:/etc/letsencrypt" \
    -v "$(pwd)/$DATA_PATH/www:/var/www/certbot" \
    certbot/certbot \
    certonly --webroot \
    -w /var/www/certbot \
    --email $EMAIL \
    -d $DOMAIN \
    --rsa-key-size $RSA_KEY_SIZE \
    --agree-tos \
    --force-renewal \
    $STAGING_ARG

# Reload nginx with real certificate
echo -e "${GREEN}Reloading nginx with new certificate...${NC}"
docker-compose -f docker-compose.yml -f docker-compose.ssl.yml exec nginx nginx -s reload

echo ""
echo -e "${GREEN}============================================${NC}"
echo -e "${GREEN}SSL Setup Complete!${NC}"
echo -e "${GREEN}============================================${NC}"
echo ""
echo "Your site is now available at: https://$DOMAIN"
echo ""
echo "Certificate files are stored in: $DATA_PATH/conf/live/$DOMAIN/"
echo ""
echo "To renew certificates, run:"
echo "  docker-compose -f docker-compose.yml -f docker-compose.ssl.yml run --rm certbot renew"
echo ""
echo "Set up auto-renewal by adding this to your crontab:"
echo "  0 0 * * * cd $(pwd) && docker-compose -f docker-compose.yml -f docker-compose.ssl.yml run --rm certbot renew && docker-compose -f docker-compose.yml -f docker-compose.ssl.yml exec nginx nginx -s reload"
