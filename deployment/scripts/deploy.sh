#!/bin/bash

# Deployment script for Taxonomy Knowledge Base
# Usage: ./deploy.sh [environment] [version]

set -e

# Configuration
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"
ENVIRONMENT="${1:-production}"
VERSION="${2:-latest}"
COMPOSE_FILE="docker-compose.prod.yml"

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

# Check prerequisites
check_prerequisites() {
    log_info "Checking prerequisites..."
    
    # Check if Docker is installed and running
    if ! command -v docker &> /dev/null; then
        log_error "Docker is not installed"
        exit 1
    fi
    
    if ! docker info &> /dev/null; then
        log_error "Docker daemon is not running"
        exit 1
    fi
    
    # Check if Docker Compose is installed
    if ! command -v docker-compose &> /dev/null; then
        log_error "Docker Compose is not installed"
        exit 1
    fi
    
    # Check if environment file exists
    ENV_FILE="$PROJECT_ROOT/deployment/environments/.env.$ENVIRONMENT"
    if [[ ! -f "$ENV_FILE" ]]; then
        log_error "Environment file not found: $ENV_FILE"
        exit 1
    fi
    
    log_success "Prerequisites check passed"
}

# Load environment configuration
load_environment() {
    log_info "Loading environment configuration for: $ENVIRONMENT"
    
    ENV_FILE="$PROJECT_ROOT/deployment/environments/.env.$ENVIRONMENT"
    if [[ -f "$ENV_FILE" ]]; then
        set -a
        source "$ENV_FILE"
        set +a
        log_success "Environment configuration loaded"
    else
        log_error "Environment file not found: $ENV_FILE"
        exit 1
    fi
}

# Backup current deployment
backup_current() {
    log_info "Creating backup of current deployment..."
    
    BACKUP_DIR="$PROJECT_ROOT/backups/$(date +%Y%m%d_%H%M%S)"
    mkdir -p "$BACKUP_DIR"
    
    # Backup database if running
    if docker-compose -f "$PROJECT_ROOT/$COMPOSE_FILE" ps postgres | grep -q "Up"; then
        log_info "Backing up database..."
        docker-compose -f "$PROJECT_ROOT/$COMPOSE_FILE" exec -T postgres \
            pg_dump -U postgres taxonomy_kb > "$BACKUP_DIR/database.sql"
        log_success "Database backup created"
    fi
    
    # Backup configuration
    cp -r "$PROJECT_ROOT/deployment/environments" "$BACKUP_DIR/"
    
    # Backup logs if they exist
    if [[ -d "$PROJECT_ROOT/logs" ]]; then
        cp -r "$PROJECT_ROOT/logs" "$BACKUP_DIR/"
    fi
    
    log_success "Backup created at: $BACKUP_DIR"
}

# Pull latest images
pull_images() {
    log_info "Pulling latest Docker images..."
    
    cd "$PROJECT_ROOT"
    docker-compose -f "$COMPOSE_FILE" pull
    
    log_success "Images pulled successfully"
}

# Deploy application
deploy() {
    log_info "Deploying Taxonomy Knowledge Base..."
    
    cd "$PROJECT_ROOT"
    
    # Set environment variables for Docker Compose
    export APP_ENV="$ENVIRONMENT"
    export IMAGE_TAG="$VERSION"
    
    # Stop existing containers
    log_info "Stopping existing containers..."
    docker-compose -f "$COMPOSE_FILE" down --remove-orphans
    
    # Start new containers
    log_info "Starting new containers..."
    docker-compose -f "$COMPOSE_FILE" up -d
    
    log_success "Deployment completed"
}

# Health check
health_check() {
    log_info "Performing health checks..."
    
    # Wait for services to start
    sleep 30
    
    # Check if main application is healthy
    MAX_RETRIES=30
    RETRY_COUNT=0
    
    while [[ $RETRY_COUNT -lt $MAX_RETRIES ]]; do
        if curl -f http://localhost:8000/health &> /dev/null; then
            log_success "Application health check passed"
            break
        fi
        
        RETRY_COUNT=$((RETRY_COUNT + 1))
        log_info "Health check attempt $RETRY_COUNT/$MAX_RETRIES..."
        sleep 10
    done
    
    if [[ $RETRY_COUNT -eq $MAX_RETRIES ]]; then
        log_error "Application health check failed"
        return 1
    fi
    
    # Check database connectivity
    if docker-compose -f "$PROJECT_ROOT/$COMPOSE_FILE" exec -T taxonomy-kb \
        python -c "from taxonomy_kb.storage.knowledge_graph_db import KnowledgeGraphDB; db = KnowledgeGraphDB(); print('Database connection OK')" &> /dev/null; then
        log_success "Database connectivity check passed"
    else
        log_warning "Database connectivity check failed"
    fi
    
    # Check Redis connectivity
    if docker-compose -f "$PROJECT_ROOT/$COMPOSE_FILE" exec -T redis redis-cli ping | grep -q "PONG"; then
        log_success "Redis connectivity check passed"
    else
        log_warning "Redis connectivity check failed"
    fi
    
    log_success "Health checks completed"
}

# Rollback deployment
rollback() {
    log_warning "Rolling back deployment..."
    
    cd "$PROJECT_ROOT"
    
    # Stop current containers
    docker-compose -f "$COMPOSE_FILE" down
    
    # Find latest backup
    LATEST_BACKUP=$(ls -t "$PROJECT_ROOT/backups" | head -n1)
    if [[ -z "$LATEST_BACKUP" ]]; then
        log_error "No backup found for rollback"
        exit 1
    fi
    
    BACKUP_PATH="$PROJECT_ROOT/backups/$LATEST_BACKUP"
    log_info "Rolling back to backup: $LATEST_BACKUP"
    
    # Restore database if backup exists
    if [[ -f "$BACKUP_PATH/database.sql" ]]; then
        log_info "Restoring database..."
        docker-compose -f "$COMPOSE_FILE" up -d postgres
        sleep 10
        docker-compose -f "$COMPOSE_FILE" exec -T postgres \
            psql -U postgres -d taxonomy_kb < "$BACKUP_PATH/database.sql"
        log_success "Database restored"
    fi
    
    # Start containers with previous version
    docker-compose -f "$COMPOSE_FILE" up -d
    
    log_success "Rollback completed"
}

# Cleanup old backups
cleanup_backups() {
    log_info "Cleaning up old backups..."
    
    BACKUP_DIR="$PROJECT_ROOT/backups"
    if [[ -d "$BACKUP_DIR" ]]; then
        # Keep only last 10 backups
        ls -t "$BACKUP_DIR" | tail -n +11 | while read -r backup; do
            rm -rf "$BACKUP_DIR/$backup"
            log_info "Removed old backup: $backup"
        done
    fi
    
    log_success "Backup cleanup completed"
}

# Show deployment status
show_status() {
    log_info "Deployment Status:"
    echo "===================="
    
    cd "$PROJECT_ROOT"
    docker-compose -f "$COMPOSE_FILE" ps
    
    echo ""
    log_info "Service URLs:"
    echo "  Application: http://localhost:8000"
    echo "  Health Check: http://localhost:8000/health"
    echo "  API Docs: http://localhost:8000/docs"
    echo "  Prometheus: http://localhost:9090"
    echo "  Grafana: http://localhost:3000"
}

# Main deployment function
main() {
    log_info "Starting deployment process..."
    log_info "Environment: $ENVIRONMENT"
    log_info "Version: $VERSION"
    
    check_prerequisites
    load_environment
    
    # Create backup before deployment
    if [[ "$ENVIRONMENT" == "production" ]]; then
        backup_current
    fi
    
    pull_images
    deploy
    
    # Perform health checks
    if health_check; then
        log_success "Deployment successful!"
        show_status
        cleanup_backups
    else
        log_error "Deployment failed health checks"
        if [[ "$ENVIRONMENT" == "production" ]]; then
            log_warning "Initiating rollback..."
            rollback
        fi
        exit 1
    fi
}

# Handle script arguments
case "${1:-deploy}" in
    "deploy")
        main
        ;;
    "rollback")
        rollback
        ;;
    "status")
        show_status
        ;;
    "health")
        health_check
        ;;
    "backup")
        backup_current
        ;;
    "cleanup")
        cleanup_backups
        ;;
    *)
        echo "Usage: $0 {deploy|rollback|status|health|backup|cleanup} [environment] [version]"
        echo ""
        echo "Commands:"
        echo "  deploy    - Deploy the application (default)"
        echo "  rollback  - Rollback to previous version"
        echo "  status    - Show deployment status"
        echo "  health    - Run health checks"
        echo "  backup    - Create backup"
        echo "  cleanup   - Clean up old backups"
        echo ""
        echo "Environments: development, staging, production"
        echo "Default environment: production"
        echo "Default version: latest"
        exit 1
        ;;
esac