#!/bin/bash

# Restore script for Taxonomy Knowledge Base
# Supports restoration from local and S3 backups

set -e

# Configuration
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"
BACKUP_DIR="${PROJECT_ROOT}/backups"
COMPOSE_FILE="docker-compose.prod.yml"

# Load environment variables
if [[ -f "${PROJECT_ROOT}/.env" ]]; then
    source "${PROJECT_ROOT}/.env"
fi

# Default configuration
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

# List available backups
list_backups() {
    log_info "Available local backups:"
    
    if [[ -d "$BACKUP_DIR" ]]; then
        ls -la "$BACKUP_DIR"/*.tar.gz 2>/dev/null | while read -r line; do
            echo "  $line"
        done
    else
        log_warning "No local backup directory found"
    fi
    
    # List S3 backups if configured
    if [[ -n "$BACKUP_S3_BUCKET" ]] && command -v aws &> /dev/null; then
        log_info "Available S3 backups:"
        aws s3 ls "s3://${BACKUP_S3_BUCKET}/backups/" --region "$AWS_REGION" | \
        grep "taxonomy-kb-backup-" | while read -r line; do
            echo "  $line"
        done
    fi
}

# Download backup from S3
download_from_s3() {
    local backup_name="$1"
    local backup_file="${backup_name}.tar.gz"
    
    if [[ -z "$BACKUP_S3_BUCKET" ]]; then
        log_error "S3 backup not configured"
        return 1
    fi
    
    log_info "Downloading backup from S3..."
    
    # Check if AWS CLI is available
    if ! command -v aws &> /dev/null; then
        log_error "AWS CLI is not installed"
        return 1
    fi
    
    # Create backup directory if it doesn't exist
    mkdir -p "$BACKUP_DIR"
    
    # Download from S3
    aws s3 cp "s3://${BACKUP_S3_BUCKET}/backups/${backup_file}" "${BACKUP_DIR}/" \
        --region "$AWS_REGION"
    
    log_success "Backup downloaded from S3: ${backup_file}"
}

# Extract backup
extract_backup() {
    local backup_name="$1"
    local backup_file="${BACKUP_DIR}/${backup_name}.tar.gz"
    local extract_dir="${BACKUP_DIR}/${backup_name}"
    
    log_info "Extracting backup: $backup_name"
    
    # Check if backup file exists
    if [[ ! -f "$backup_file" ]]; then
        log_error "Backup file not found: $backup_file"
        return 1
    fi
    
    # Extract backup
    cd "$BACKUP_DIR"
    tar -xzf "${backup_name}.tar.gz"
    
    log_success "Backup extracted to: $extract_dir"
    echo "$extract_dir"
}

# Verify backup before restoration
verify_backup_before_restore() {
    local backup_path="$1"
    log_info "Verifying backup before restoration..."
    
    # Check if metadata exists
    if [[ ! -f "${backup_path}/metadata.json" ]]; then
        log_warning "Backup metadata not found"
    else
        log_info "Backup metadata:"
        cat "${backup_path}/metadata.json" | jq '.' 2>/dev/null || cat "${backup_path}/metadata.json"
    fi
    
    # Check for required components
    local has_database=false
    local has_redis=false
    
    if [[ -f "${backup_path}/database.sql.gz" ]]; then
        has_database=true
        log_success "Database backup found"
    else
        log_warning "Database backup not found"
    fi
    
    if [[ -f "${backup_path}/redis.rdb.gz" ]]; then
        has_redis=true
        log_success "Redis backup found"
    else
        log_warning "Redis backup not found"
    fi
    
    if [[ "$has_database" == false ]]; then
        log_error "No database backup found, cannot proceed with restoration"
        return 1
    fi
    
    log_success "Backup verification completed"
}

# Stop services
stop_services() {
    log_info "Stopping services..."
    
    cd "$PROJECT_ROOT"
    docker-compose -f "$COMPOSE_FILE" down
    
    log_success "Services stopped"
}

# Start services
start_services() {
    log_info "Starting services..."
    
    cd "$PROJECT_ROOT"
    docker-compose -f "$COMPOSE_FILE" up -d
    
    # Wait for services to be ready
    log_info "Waiting for services to be ready..."
    sleep 30
    
    log_success "Services started"
}

# Restore database
restore_database() {
    local backup_path="$1"
    local database_backup="${backup_path}/database.sql.gz"
    
    if [[ ! -f "$database_backup" ]]; then
        log_warning "Database backup not found, skipping database restoration"
        return 0
    fi
    
    log_info "Restoring PostgreSQL database..."
    
    cd "$PROJECT_ROOT"
    
    # Start only PostgreSQL for restoration
    docker-compose -f "$COMPOSE_FILE" up -d postgres
    
    # Wait for PostgreSQL to be ready
    log_info "Waiting for PostgreSQL to be ready..."
    sleep 15
    
    # Drop existing database and recreate
    docker-compose -f "$COMPOSE_FILE" exec -T postgres \
        psql -U postgres -c "DROP DATABASE IF EXISTS taxonomy_kb;"
    
    docker-compose -f "$COMPOSE_FILE" exec -T postgres \
        psql -U postgres -c "CREATE DATABASE taxonomy_kb;"
    
    # Restore database
    zcat "$database_backup" | docker-compose -f "$COMPOSE_FILE" exec -T postgres \
        psql -U postgres -d taxonomy_kb
    
    log_success "Database restoration completed"
}

# Restore Redis
restore_redis() {
    local backup_path="$1"
    local redis_backup="${backup_path}/redis.rdb.gz"
    
    if [[ ! -f "$redis_backup" ]]; then
        log_warning "Redis backup not found, skipping Redis restoration"
        return 0
    fi
    
    log_info "Restoring Redis data..."
    
    cd "$PROJECT_ROOT"
    
    # Stop Redis to restore data
    docker-compose -f "$COMPOSE_FILE" stop redis
    
    # Copy Redis backup to container volume
    # This is a simplified approach - in production, you might need to handle volumes differently
    zcat "$redis_backup" > /tmp/redis_restore.rdb
    
    # Start Redis
    docker-compose -f "$COMPOSE_FILE" up -d redis
    
    # Wait for Redis to be ready
    sleep 10
    
    # Load the backup (this is a simplified approach)
    docker-compose -f "$COMPOSE_FILE" exec -T redis redis-cli FLUSHALL
    docker cp /tmp/redis_restore.rdb $(docker-compose -f "$COMPOSE_FILE" ps -q redis):/data/dump.rdb
    docker-compose -f "$COMPOSE_FILE" restart redis
    
    # Clean up temporary file
    rm -f /tmp/redis_restore.rdb
    
    log_success "Redis restoration completed"
}

# Restore application data
restore_application_data() {
    local backup_path="$1"
    log_info "Restoring application data..."
    
    # Restore configuration files
    if [[ -d "${backup_path}/environments" ]]; then
        log_info "Restoring configuration files..."
        cp -r "${backup_path}/environments" "${PROJECT_ROOT}/deployment/"
        log_success "Configuration files restored"
    fi
    
    # Restore knowledge base data
    if [[ -d "${backup_path}/knowledge_base" ]]; then
        log_info "Restoring knowledge base data..."
        rm -rf "${PROJECT_ROOT}/knowledge_base"
        cp -r "${backup_path}/knowledge_base" "${PROJECT_ROOT}/"
        log_success "Knowledge base data restored"
    fi
    
    # Restore SSL certificates
    if [[ -d "${backup_path}/ssl" ]]; then
        log_info "Restoring SSL certificates..."
        mkdir -p "${PROJECT_ROOT}/deployment/ssl"
        cp -r "${backup_path}/ssl"/* "${PROJECT_ROOT}/deployment/ssl/"
        log_success "SSL certificates restored"
    fi
    
    log_success "Application data restoration completed"
}

# Verify restoration
verify_restoration() {
    log_info "Verifying restoration..."
    
    # Wait for services to be fully ready
    sleep 30
    
    # Check if main application is healthy
    local max_retries=30
    local retry_count=0
    
    while [[ $retry_count -lt $max_retries ]]; do
        if curl -f http://localhost:8000/health &> /dev/null; then
            log_success "Application health check passed"
            break
        fi
        
        retry_count=$((retry_count + 1))
        log_info "Health check attempt $retry_count/$max_retries..."
        sleep 10
    done
    
    if [[ $retry_count -eq $max_retries ]]; then
        log_error "Application health check failed after restoration"
        return 1
    fi
    
    # Check database connectivity
    if docker-compose -f "$PROJECT_ROOT/$COMPOSE_FILE" exec -T taxonomy-kb \
        python -c "from taxonomy_kb.storage.knowledge_graph_db import KnowledgeGraphDB; db = KnowledgeGraphDB(); print('Database connection OK')" &> /dev/null; then
        log_success "Database connectivity verified"
    else
        log_warning "Database connectivity check failed"
    fi
    
    # Check Redis connectivity
    if docker-compose -f "$PROJECT_ROOT/$COMPOSE_FILE" exec -T redis redis-cli ping | grep -q "PONG"; then
        log_success "Redis connectivity verified"
    else
        log_warning "Redis connectivity check failed"
    fi
    
    log_success "Restoration verification completed"
}

# Create restoration point
create_restoration_point() {
    log_info "Creating restoration point before restore..."
    
    local restore_point_name="pre-restore-$(date +%Y%m%d_%H%M%S)"
    
    # Run backup script to create restoration point
    "${SCRIPT_DIR}/backup.sh" backup
    
    log_success "Restoration point created"
}

# Main restoration function
restore_backup() {
    local backup_name="$1"
    local skip_confirmation="$2"
    
    if [[ -z "$backup_name" ]]; then
        log_error "Backup name is required"
        list_backups
        exit 1
    fi
    
    log_info "Starting restoration process..."
    log_info "Backup: $backup_name"
    
    # Confirmation prompt
    if [[ "$skip_confirmation" != "--yes" ]]; then
        echo -n "This will overwrite the current system. Are you sure? (yes/no): "
        read -r confirmation
        if [[ "$confirmation" != "yes" ]]; then
            log_info "Restoration cancelled"
            exit 0
        fi
    fi
    
    # Check if backup exists locally, if not try to download from S3
    local backup_file="${BACKUP_DIR}/${backup_name}.tar.gz"
    if [[ ! -f "$backup_file" ]]; then
        log_info "Backup not found locally, attempting to download from S3..."
        download_from_s3 "$backup_name"
    fi
    
    # Extract backup
    local backup_path
    backup_path=$(extract_backup "$backup_name")
    
    # Verify backup
    if ! verify_backup_before_restore "$backup_path"; then
        log_error "Backup verification failed"
        exit 1
    fi
    
    # Create restoration point
    create_restoration_point
    
    # Stop services
    stop_services
    
    # Restore components
    if restore_database "$backup_path" && \
       restore_redis "$backup_path" && \
       restore_application_data "$backup_path"; then
        
        # Start services
        start_services
        
        # Verify restoration
        if verify_restoration; then
            log_success "Restoration completed successfully!"
            log_info "System has been restored from backup: $backup_name"
        else
            log_error "Restoration verification failed"
            exit 1
        fi
    else
        log_error "Restoration process failed"
        exit 1
    fi
    
    # Clean up extracted backup
    rm -rf "$backup_path"
}

# Handle script arguments
case "${1:-list}" in
    "list")
        list_backups
        ;;
    "restore")
        if [[ -n "$2" ]]; then
            restore_backup "$2" "$3"
        else
            echo "Usage: $0 restore <backup-name> [--yes]"
            echo ""
            list_backups
            exit 1
        fi
        ;;
    "download")
        if [[ -n "$2" ]]; then
            download_from_s3 "$2"
        else
            echo "Usage: $0 download <backup-name>"
            exit 1
        fi
        ;;
    *)
        echo "Usage: $0 {list|restore|download} [backup-name] [--yes]"
        echo ""
        echo "Commands:"
        echo "  list     - List available backups (default)"
        echo "  restore  - Restore from backup"
        echo "  download - Download backup from S3"
        echo ""
        echo "Options:"
        echo "  --yes    - Skip confirmation prompt"
        exit 1
        ;;
esac