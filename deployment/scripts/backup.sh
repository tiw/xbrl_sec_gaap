#!/bin/bash

# Backup script for Taxonomy Knowledge Base
# Supports local and S3 backups with retention policies

set -e

# Configuration
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"
BACKUP_DIR="${PROJECT_ROOT}/backups"
TIMESTAMP=$(date +%Y%m%d_%H%M%S)
BACKUP_NAME="taxonomy-kb-backup-${TIMESTAMP}"
COMPOSE_FILE="docker-compose.prod.yml"

# Load environment variables
if [[ -f "${PROJECT_ROOT}/.env" ]]; then
    source "${PROJECT_ROOT}/.env"
fi

# Default configuration
BACKUP_RETENTION_DAYS=${BACKUP_RETENTION_DAYS:-30}
BACKUP_S3_BUCKET=${BACKUP_S3_BUCKET:-""}
AWS_REGION=${AWS_REGION:-"us-east-1"}

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Logging functions
log_info() {
    echo -e "${BLUE}[INFO]${NC} $1"
}

log_success() {
    echo -e "${GREEN}[SUCCESS]${NC} $1"
}

log_warning() {
    echo -e "${YELLOW}[WARNING]${NC} $1"
}

log_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

# Create backup directory
create_backup_dir() {
    local backup_path="${BACKUP_DIR}/${BACKUP_NAME}"
    mkdir -p "$backup_path"
    echo "$backup_path"
}

# Backup database
backup_database() {
    local backup_path="$1"
    log_info "Backing up PostgreSQL database..."
    
    cd "$PROJECT_ROOT"
    
    # Check if database container is running
    if ! docker-compose -f "$COMPOSE_FILE" ps postgres | grep -q "Up"; then
        log_error "PostgreSQL container is not running"
        return 1
    fi
    
    # Create database backup
    docker-compose -f "$COMPOSE_FILE" exec -T postgres \
        pg_dump -U postgres -h localhost taxonomy_kb \
        --verbose --clean --no-owner --no-privileges \
        > "${backup_path}/database.sql"
    
    # Compress the backup
    gzip "${backup_path}/database.sql"
    
    log_success "Database backup completed: ${backup_path}/database.sql.gz"
}

# Backup Redis data
backup_redis() {
    local backup_path="$1"
    log_info "Backing up Redis data..."
    
    cd "$PROJECT_ROOT"
    
    # Check if Redis container is running
    if ! docker-compose -f "$COMPOSE_FILE" ps redis | grep -q "Up"; then
        log_warning "Redis container is not running, skipping Redis backup"
        return 0
    fi
    
    # Create Redis backup
    docker-compose -f "$COMPOSE_FILE" exec -T redis \
        redis-cli --rdb - > "${backup_path}/redis.rdb"
    
    # Compress the backup
    gzip "${backup_path}/redis.rdb"
    
    log_success "Redis backup completed: ${backup_path}/redis.rdb.gz"
}

# Backup application data
backup_application_data() {
    local backup_path="$1"
    log_info "Backing up application data..."
    
    # Backup configuration files
    if [[ -d "${PROJECT_ROOT}/deployment/environments" ]]; then
        cp -r "${PROJECT_ROOT}/deployment/environments" "${backup_path}/"
        log_info "Configuration files backed up"
    fi
    
    # Backup knowledge base data
    if [[ -d "${PROJECT_ROOT}/knowledge_base" ]]; then
        cp -r "${PROJECT_ROOT}/knowledge_base" "${backup_path}/"
        log_info "Knowledge base data backed up"
    fi
    
    # Backup logs (last 7 days)
    if [[ -d "${PROJECT_ROOT}/logs" ]]; then
        mkdir -p "${backup_path}/logs"
        find "${PROJECT_ROOT}/logs" -name "*.log" -mtime -7 -exec cp {} "${backup_path}/logs/" \;
        log_info "Recent logs backed up"
    fi
    
    # Backup SSL certificates if they exist
    if [[ -d "${PROJECT_ROOT}/deployment/ssl" ]]; then
        cp -r "${PROJECT_ROOT}/deployment/ssl" "${backup_path}/"
        log_info "SSL certificates backed up"
    fi
    
    log_success "Application data backup completed"
}

# Create backup metadata
create_backup_metadata() {
    local backup_path="$1"
    log_info "Creating backup metadata..."
    
    cat > "${backup_path}/metadata.json" << EOF
{
    "backup_name": "${BACKUP_NAME}",
    "timestamp": "${TIMESTAMP}",
    "date": "$(date -u +%Y-%m-%dT%H:%M:%SZ)",
    "environment": "${APP_ENV:-production}",
    "version": "$(git rev-parse HEAD 2>/dev/null || echo 'unknown')",
    "components": {
        "database": $([ -f "${backup_path}/database.sql.gz" ] && echo "true" || echo "false"),
        "redis": $([ -f "${backup_path}/redis.rdb.gz" ] && echo "true" || echo "false"),
        "application_data": true
    },
    "size_bytes": $(du -sb "${backup_path}" | cut -f1)
}
EOF
    
    log_success "Backup metadata created"
}

# Compress backup
compress_backup() {
    local backup_path="$1"
    log_info "Compressing backup..."
    
    cd "$BACKUP_DIR"
    tar -czf "${BACKUP_NAME}.tar.gz" "$BACKUP_NAME"
    rm -rf "$BACKUP_NAME"
    
    local compressed_size=$(du -h "${BACKUP_NAME}.tar.gz" | cut -f1)
    log_success "Backup compressed: ${BACKUP_NAME}.tar.gz (${compressed_size})"
}

# Upload to S3
upload_to_s3() {
    local backup_file="${BACKUP_DIR}/${BACKUP_NAME}.tar.gz"
    
    if [[ -z "$BACKUP_S3_BUCKET" ]]; then
        log_info "S3 backup not configured, skipping upload"
        return 0
    fi
    
    log_info "Uploading backup to S3..."
    
    # Check if AWS CLI is available
    if ! command -v aws &> /dev/null; then
        log_error "AWS CLI is not installed"
        return 1
    fi
    
    # Upload to S3
    aws s3 cp "$backup_file" "s3://${BACKUP_S3_BUCKET}/backups/" \
        --region "$AWS_REGION" \
        --storage-class STANDARD_IA
    
    log_success "Backup uploaded to S3: s3://${BACKUP_S3_BUCKET}/backups/${BACKUP_NAME}.tar.gz"
}

# Clean up old backups
cleanup_old_backups() {
    log_info "Cleaning up old backups..."
    
    # Clean up local backups
    if [[ -d "$BACKUP_DIR" ]]; then
        find "$BACKUP_DIR" -name "taxonomy-kb-backup-*.tar.gz" -mtime +$BACKUP_RETENTION_DAYS -delete
        local deleted_count=$(find "$BACKUP_DIR" -name "taxonomy-kb-backup-*.tar.gz" -mtime +$BACKUP_RETENTION_DAYS | wc -l)
        log_info "Deleted $deleted_count old local backups"
    fi
    
    # Clean up S3 backups
    if [[ -n "$BACKUP_S3_BUCKET" ]] && command -v aws &> /dev/null; then
        local cutoff_date=$(date -d "${BACKUP_RETENTION_DAYS} days ago" +%Y-%m-%d)
        aws s3 ls "s3://${BACKUP_S3_BUCKET}/backups/" --region "$AWS_REGION" | \
        while read -r line; do
            local file_date=$(echo "$line" | awk '{print $1}')
            local file_name=$(echo "$line" | awk '{print $4}')
            
            if [[ "$file_date" < "$cutoff_date" ]] && [[ "$file_name" == taxonomy-kb-backup-* ]]; then
                aws s3 rm "s3://${BACKUP_S3_BUCKET}/backups/${file_name}" --region "$AWS_REGION"
                log_info "Deleted old S3 backup: $file_name"
            fi
        done
    fi
    
    log_success "Old backup cleanup completed"
}

# Verify backup integrity
verify_backup() {
    local backup_file="${BACKUP_DIR}/${BACKUP_NAME}.tar.gz"
    log_info "Verifying backup integrity..."
    
    # Test tar file integrity
    if tar -tzf "$backup_file" > /dev/null 2>&1; then
        log_success "Backup file integrity verified"
    else
        log_error "Backup file is corrupted"
        return 1
    fi
    
    # Check if database backup exists and is valid
    if tar -tzf "$backup_file" | grep -q "database.sql.gz"; then
        log_success "Database backup found in archive"
    else
        log_warning "Database backup not found in archive"
    fi
}

# Send notification
send_notification() {
    local status="$1"
    local message="$2"
    
    # Placeholder for notification system (Slack, email, etc.)
    log_info "Notification: $status - $message"
    
    # Example: Send to Slack webhook
    # if [[ -n "$SLACK_WEBHOOK_URL" ]]; then
    #     curl -X POST -H 'Content-type: application/json' \
    #         --data "{\"text\":\"Backup $status: $message\"}" \
    #         "$SLACK_WEBHOOK_URL"
    # fi
}

# Main backup function
main() {
    log_info "Starting backup process..."
    log_info "Backup name: $BACKUP_NAME"
    
    local backup_path
    backup_path=$(create_backup_dir)
    
    # Perform backups
    if backup_database "$backup_path" && \
       backup_redis "$backup_path" && \
       backup_application_data "$backup_path"; then
        
        create_backup_metadata "$backup_path"
        compress_backup "$backup_path"
        
        if verify_backup; then
            upload_to_s3
            cleanup_old_backups
            
            local backup_size=$(du -h "${BACKUP_DIR}/${BACKUP_NAME}.tar.gz" | cut -f1)
            log_success "Backup completed successfully!"
            log_info "Backup size: $backup_size"
            log_info "Backup location: ${BACKUP_DIR}/${BACKUP_NAME}.tar.gz"
            
            send_notification "SUCCESS" "Backup completed successfully (${backup_size})"
        else
            log_error "Backup verification failed"
            send_notification "FAILED" "Backup verification failed"
            exit 1
        fi
    else
        log_error "Backup process failed"
        send_notification "FAILED" "Backup process failed"
        exit 1
    fi
}

# Handle script arguments
case "${1:-backup}" in
    "backup")
        main
        ;;
    "cleanup")
        cleanup_old_backups
        ;;
    "verify")
        if [[ -n "$2" ]]; then
            BACKUP_NAME="$2"
            verify_backup
        else
            echo "Usage: $0 verify <backup-name>"
            exit 1
        fi
        ;;
    *)
        echo "Usage: $0 {backup|cleanup|verify} [backup-name]"
        echo ""
        echo "Commands:"
        echo "  backup   - Create a new backup (default)"
        echo "  cleanup  - Clean up old backups"
        echo "  verify   - Verify backup integrity"
        exit 1
        ;;
esac