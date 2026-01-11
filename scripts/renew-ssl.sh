#!/bin/bash

# ============================================
# SSL Certificate Renewal Script
# ============================================
# Add this to crontab for automatic renewal:
#   0 0 1,15 * * /path/to/scripts/renew-ssl.sh >> /var/log/ssl-renewal.log 2>&1

set -e

# Change to project directory
cd "$(dirname "$0")/.."

echo "============================================"
echo "SSL Certificate Renewal - $(date)"
echo "============================================"

# Run certbot renewal
docker-compose -f docker-compose.yml -f docker-compose.ssl.yml run --rm certbot renew

# Check if renewal was successful
if [ $? -eq 0 ]; then
    echo "Certificate renewal check completed."

    # Reload nginx to pick up new certificates
    docker-compose -f docker-compose.yml -f docker-compose.ssl.yml exec -T nginx nginx -s reload

    if [ $? -eq 0 ]; then
        echo "Nginx reloaded successfully."
    else
        echo "Warning: Failed to reload nginx. Manual intervention may be required."
    fi
else
    echo "Error: Certificate renewal failed!"
    exit 1
fi

echo "============================================"
echo "Renewal process completed at $(date)"
echo "============================================"
