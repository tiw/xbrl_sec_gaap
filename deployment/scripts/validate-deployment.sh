#!/bin/bash

# Deployment validation script for Taxonomy Knowledge Base
# Validates that all components are properly deployed and configured

set -e

# Configuration
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"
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

# Validation results
VALIDATION_RESULTS=()

# Add validation result
add_result() {
    local status="$1"
    local message="$2"
    VALIDATION_RESULTS+=("$status:$message")
}

# Validate environment configuration
validate_environment() {
    log_info "Validating environment configuration..."
    
    # Check if .env file exists
    if [[ -f "$PROJECT_ROOT/.env" ]]; then
        add_result "PASS" "Environment file exists"
    else
        add_result "FAIL" "Environment file (.env) not found"
        return 1
    fi
    
    # Load environment variables
    source "$PROJECT_ROOT/.env"
    
    # Check required variables
    local required_vars=(
        "SECRET_KEY"
        "JWT_SECRET_KEY"
        "POSTGRES_PASSWORD"
        "DATABASE_URL"
        "REDIS_URL"
    )
    
    for var in "${required_vars[@]}"; do
        if [[ -n "${!var}" ]]; then
            add_result "PASS" "Required variable $var is set"
        else
            add_result "FAIL" "Required variable $var is not set"
        fi
    done
    
    # Validate configuration using config manager
    if python3 "$PROJECT_ROOT/deployment/config_manager.py" --validate &>/dev/null; then
        add_result "PASS" "Configuration validation passed"
    else
        add_result "FAIL" "Configuration validation failed"
    fi
}

# Validate Docker setup
validate_docker() {
    log_info "Validating Docker setup..."
    
    # Check if Docker is installed
    if command -v docker &> /dev/null; then
        add_result "PASS" "Docker is installed"
    else
        add_result "FAIL" "Docker is not installed"
        return 1
    fi
    
    # Check if Docker is running
    if docker info &> /dev/null; then
        add_result "PASS" "Docker daemon is running"
    else
        add_result "FAIL" "Docker daemon is not running"
        return 1
    fi
    
    # Check if Docker Compose is installed
    if command -v docker-compose &> /dev/null; then
        add_result "PASS" "Docker Compose is installed"
    else
        add_result "FAIL" "Docker Compose is not installed"
        return 1
    fi
    
    # Check Docker Compose file
    if [[ -f "$PROJECT_ROOT/$COMPOSE_FILE" ]]; then
        add_result "PASS" "Docker Compose file exists"
    else
        add_result "FAIL" "Docker Compose file not found"
        return 1
    fi
    
    # Validate Docker Compose configuration
    cd "$PROJECT_ROOT"
    if docker-compose -f "$COMPOSE_FILE" config &> /dev/null; then
        add_result "PASS" "Docker Compose configuration is valid"
    else
        add_result "FAIL" "Docker Compose configuration is invalid"
    fi
}

# Validate services
validate_services() {
    log_info "Validating services..."
    
    cd "$PROJECT_ROOT"
    
    # Check if services are running
    local services=(
        "taxonomy-kb-prod"
        "taxonomy-redis"
        "taxonomy-postgres"
        "taxonomy-nginx"
        "taxonomy-prometheus"
        "taxonomy-grafana"
    )
    
    for service in "${services[@]}"; do
        if docker ps --format "table {{.Names}}\t{{.Status}}" | grep -q "$service.*Up"; then
            add_result "PASS" "Service $service is running"
        else
            add_result "FAIL" "Service $service is not running"
        fi
    done
}

# Validate network connectivity
validate_connectivity() {
    log_info "Validating network connectivity..."
    
    # Test API endpoint
    if curl -f -s --max-time 10 "http://localhost:8000/health" > /dev/null; then
        add_result "PASS" "API endpoint is accessible"
    else
        add_result "FAIL" "API endpoint is not accessible"
    fi
    
    # Test Prometheus
    if curl -f -s --max-time 10 "http://localhost:9090/-/healthy" > /dev/null; then
        add_result "PASS" "Prometheus is accessible"
    else
        add_result "FAIL" "Prometheus is not accessible"
    fi
    
    # Test Grafana
    if curl -f -s --max-time 10 "http://localhost:3000/api/health" > /dev/null; then
        add_result "PASS" "Grafana is accessible"
    else
        add_result "FAIL" "Grafana is not accessible"
    fi
}

# Validate database
validate_database() {
    log_info "Validating database..."
    
    cd "$PROJECT_ROOT"
    
    # Test database connection
    if docker-compose -f "$COMPOSE_FILE" exec -T postgres \
        psql -U postgres -d taxonomy_kb -c "SELECT 1;" &> /dev/null; then
        add_result "PASS" "Database connection is working"
    else
        add_result "FAIL" "Database connection failed"
        return 1
    fi
    
    # Check if required tables exist
    local table_count
    table_count=$(docker-compose -f "$COMPOSE_FILE" exec -T postgres \
        psql -U postgres -d taxonomy_kb -t -c "SELECT count(*) FROM information_schema.tables WHERE table_schema='public';" | tr -d ' ')
    
    if [[ $table_count -gt 0 ]]; then
        add_result "PASS" "Database has $table_count tables"
    else
        add_result "WARNING" "Database has no tables (may be expected for fresh deployment)"
    fi
}

# Validate Redis
validate_redis() {
    log_info "Validating Redis..."
    
    cd "$PROJECT_ROOT"
    
    # Test Redis connection
    if docker-compose -f "$COMPOSE_FILE" exec -T redis redis-cli ping | grep -q "PONG"; then
        add_result "PASS" "Redis connection is working"
    else
        add_result "FAIL" "Redis connection failed"
    fi
}

# Validate SSL configuration
validate_ssl() {
    log_info "Validating SSL configuration..."
    
    # Check if SSL is enabled
    if [[ -f "$PROJECT_ROOT/.env" ]]; then
        source "$PROJECT_ROOT/.env"
        
        if [[ "$SSL_ENABLED" == "true" ]]; then
            # Check SSL certificate files
            if [[ -f "$PROJECT_ROOT/deployment/ssl/cert.pem" ]] && [[ -f "$PROJECT_ROOT/deployment/ssl/key.pem" ]]; then
                add_result "PASS" "SSL certificate files exist"
                
                # Validate certificate
                if openssl x509 -in "$PROJECT_ROOT/deployment/ssl/cert.pem" -noout -checkend 86400 &> /dev/null; then
                    add_result "PASS" "SSL certificate is valid"
                else
                    add_result "FAIL" "SSL certificate is invalid or expiring soon"
                fi
            else
                add_result "FAIL" "SSL certificate files not found"
            fi
        else
            add_result "INFO" "SSL is not enabled"
        fi
    fi
}

# Validate backup configuration
validate_backup() {
    log_info "Validating backup configuration..."
    
    # Check if backup script exists and is executable
    if [[ -x "$PROJECT_ROOT/deployment/scripts/backup.sh" ]]; then
        add_result "PASS" "Backup script is executable"
    else
        add_result "FAIL" "Backup script is not executable"
    fi
    
    # Check backup directory
    if [[ -d "$PROJECT_ROOT/backups" ]]; then
        add_result "PASS" "Backup directory exists"
    else
        add_result "WARNING" "Backup directory does not exist (will be created on first backup)"
    fi
    
    # Check S3 configuration if enabled
    if [[ -f "$PROJECT_ROOT/.env" ]]; then
        source "$PROJECT_ROOT/.env"
        
        if [[ -n "$BACKUP_S3_BUCKET" ]]; then
            if command -v aws &> /dev/null; then
                add_result "PASS" "AWS CLI is installed for S3 backups"
            else
                add_result "FAIL" "AWS CLI is not installed but S3 backup is configured"
            fi
        else
            add_result "INFO" "S3 backup is not configured"
        fi
    fi
}

# Validate monitoring
validate_monitoring() {
    log_info "Validating monitoring configuration..."
    
    # Check Prometheus configuration
    if [[ -f "$PROJECT_ROOT/deployment/prometheus.yml" ]]; then
        add_result "PASS" "Prometheus configuration file exists"
    else
        add_result "FAIL" "Prometheus configuration file not found"
    fi
    
    # Check alert rules
    if [[ -f "$PROJECT_ROOT/deployment/alert_rules.yml" ]]; then
        add_result "PASS" "Alert rules file exists"
    else
        add_result "FAIL" "Alert rules file not found"
    fi
    
    # Check Grafana dashboards
    if [[ -d "$PROJECT_ROOT/deployment/grafana/dashboards" ]]; then
        add_result "PASS" "Grafana dashboards directory exists"
    else
        add_result "FAIL" "Grafana dashboards directory not found"
    fi
}

# Validate security
validate_security() {
    log_info "Validating security configuration..."
    
    # Check if secrets are set
    if [[ -f "$PROJECT_ROOT/.env" ]]; then
        source "$PROJECT_ROOT/.env"
        
        # Check secret strength
        if [[ ${#SECRET_KEY} -ge 32 ]]; then
            add_result "PASS" "SECRET_KEY has adequate length"
        else
            add_result "FAIL" "SECRET_KEY is too short (should be at least 32 characters)"
        fi
        
        if [[ ${#JWT_SECRET_KEY} -ge 32 ]]; then
            add_result "PASS" "JWT_SECRET_KEY has adequate length"
        else
            add_result "FAIL" "JWT_SECRET_KEY is too short (should be at least 32 characters)"
        fi
        
        # Check if default passwords are used
        if [[ "$POSTGRES_PASSWORD" == "change_me_in_production" ]]; then
            add_result "FAIL" "Default PostgreSQL password is being used"
        else
            add_result "PASS" "PostgreSQL password has been changed from default"
        fi
    fi
    
    # Check file permissions
    if [[ -f "$PROJECT_ROOT/.env" ]]; then
        local env_perms
        env_perms=$(stat -c "%a" "$PROJECT_ROOT/.env")
        if [[ "$env_perms" == "600" ]] || [[ "$env_perms" == "644" ]]; then
            add_result "PASS" "Environment file has appropriate permissions"
        else
            add_result "WARNING" "Environment file permissions should be restricted (600 or 644)"
        fi
    fi
}

# Generate validation report
generate_report() {
    log_info "Generating validation report..."
    
    local total_checks=0
    local passed_checks=0
    local failed_checks=0
    local warning_checks=0
    
    echo ""
    echo "=================================="
    echo "DEPLOYMENT VALIDATION REPORT"
    echo "=================================="
    echo "Timestamp: $(date)"
    echo ""
    
    for result in "${VALIDATION_RESULTS[@]}"; do
        local status="${result%%:*}"
        local message="${result#*:}"
        
        case "$status" in
            "PASS")
                echo -e "${GREEN}✓${NC} $message"
                ((passed_checks++))
                ;;
            "FAIL")
                echo -e "${RED}✗${NC} $message"
                ((failed_checks++))
                ;;
            "WARNING")
                echo -e "${YELLOW}⚠${NC} $message"
                ((warning_checks++))
                ;;
            "INFO")
                echo -e "${BLUE}ℹ${NC} $message"
                ;;
        esac
        ((total_checks++))
    done
    
    echo ""
    echo "=================================="
    echo "SUMMARY"
    echo "=================================="
    echo "Total checks: $total_checks"
    echo -e "Passed: ${GREEN}$passed_checks${NC}"
    echo -e "Failed: ${RED}$failed_checks${NC}"
    echo -e "Warnings: ${YELLOW}$warning_checks${NC}"
    echo ""
    
    if [[ $failed_checks -eq 0 ]]; then
        echo -e "${GREEN}✓ DEPLOYMENT VALIDATION PASSED${NC}"
        if [[ $warning_checks -gt 0 ]]; then
            echo -e "${YELLOW}⚠ There are $warning_checks warnings to review${NC}"
        fi
        return 0
    else
        echo -e "${RED}✗ DEPLOYMENT VALIDATION FAILED${NC}"
        echo -e "${RED}Please fix the $failed_checks failed checks before proceeding${NC}"
        return 1
    fi
}

# Main validation function
main() {
    log_info "Starting deployment validation..."
    
    validate_environment
    validate_docker
    validate_services
    validate_connectivity
    validate_database
    validate_redis
    validate_ssl
    validate_backup
    validate_monitoring
    validate_security
    
    generate_report
}

# Handle script arguments
case "${1:-validate}" in
    "validate")
        main
        ;;
    "environment")
        validate_environment && echo "Environment validation passed"
        ;;
    "docker")
        validate_docker && echo "Docker validation passed"
        ;;
    "services")
        validate_services && echo "Services validation passed"
        ;;
    "connectivity")
        validate_connectivity && echo "Connectivity validation passed"
        ;;
    "database")
        validate_database && echo "Database validation passed"
        ;;
    "security")
        validate_security && echo "Security validation passed"
        ;;
    *)
        echo "Usage: $0 {validate|environment|docker|services|connectivity|database|security}"
        echo ""
        echo "Commands:"
        echo "  validate      - Run all validations (default)"
        echo "  environment   - Validate environment configuration"
        echo "  docker        - Validate Docker setup"
        echo "  services      - Validate running services"
        echo "  connectivity  - Validate network connectivity"
        echo "  database      - Validate database setup"
        echo "  security      - Validate security configuration"
        exit 1
        ;;
esac