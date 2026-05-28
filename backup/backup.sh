#!/bin/bash
# ArogyaMart Database Backup Script
DATE=$(date +%Y-%m-%d_%H-%M-%S)
BACKUP_FILE="arogyamart_backup_$DATE.sql"

# Dump MySQL database
mysqldump -u root -p ecommerce_db > /backup/$BACKUP_FILE

echo "Backup created: $BACKUP_FILE"

# Upload to S3
aws s3 cp /backup/$BACKUP_FILE s3://arogyamart-images/backups/$BACKUP_FILE

echo "Backup uploaded to S3"