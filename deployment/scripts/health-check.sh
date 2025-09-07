#!/bin/bash

# Health check script for Taxonomy Knowledge Base
# Performs comprehensive health checks on all system components

set -e

# Configuration
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"
COMPOSE_FILE="docker-compose.prod.yml"

# Default endpoints
API_ENDPOINT="http://localhost:8000"
PROMETHEUS_ENDPOINT="http://localhost:9090"
GRAFANA_ENDPOINT="http://localhost:3000"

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

# Check if a service is responding
check_http_endpoint() {
    local endpoint="$1"
    local service_name="$2"
    local timeout="${3:-10}"
    
    if curl -f -s --max-time "$timeout" "$endpoint" > /dev/null 2>&1; then
        log_success "$service_name is responding"
        return 0
    else
        log_error "$service_name is not responding"
        return 1
    fi
}

# Check Docker containers
check_containers() {
    log_info "Checking Docker containers..."
    
    cd "$PROJECT_ROOT"
    
    local containers=(
        "taxonomy-kb-prod:Taxonomy KB API"
        "taxonomy-redis:Redis"
        "taxonomy-postgres:PostgreSQL"
        "taxonomy-nginx:Nginx"
        "taxonomy-prometheus:Prometheus"
        "taxonomy-grafana:Grafana"
    )
    
    local all_healthy=true
    
    for container_info in "${containers[@]}"; do
        local container_name="${container_info%%:*}"
        local service_name="${container_info##*:}"
        
        if docker ps --format "table {{.Names}}\t{{.Status}}" | grep -q "$container_name.*Up"; then
            log_success "$service_name container is running"
        else
            log_error "$service_name container is not running"
            all_healthy=false
        fi
    done
    
    return $([ "$all_healthy" = true ] && echo 0 || echo 1)
}

# Check API health
check_api_health() {
    log_info "Checking API health..."
    
    # Basic health check
    if check_http_endpoint "$API_ENDPOINT/health" "API Health Endpoint"; then
        # Get detailed health information
        local health_response
        health_response=$(curl -s "$API_ENDPOINT/health" 2>/dev/null)
        
        if echo "$health_response" | grep -q '"status":"healthy"'; then
            log_success "API health status is healthy"
        else
            log_warning "API health status is not optimal"
            echo "Health response: $health_response"
        fi
    else
        return 1
    fi
    
    # Check API documentation
    if check_http_endpoint "$API_ENDPOINT/docs" "API Documentation"; then
        log_success "API documentation is accessible"
    else
        log_warning "API documentation is not accessible"
    fi
    
    # Test a simple API endpoint
    if check_http_endpoint "$API_ENDPOINT/api/v1/concepts" "Concepts API Endpoint"; then
        log_success "Concepts API is responding"
    else
        log_error "Concepts API is not responding"
        return 1
    fi
}

# Check database connectivity
check_database() {
    log_info "Checking database connectivity..."
    
    cd "$PROJECT_ROOT"
    
    # Check if PostgreSQL container is running
    if ! docker-compose -f "$COMPOSE_FILE" ps postgres | grep -q "Up"; then
        log_error "PostgreSQL container is not running"
        return 1
    fi
    
    # Test database connection
    if docker-compose -f "$COMPOSE_FILE" exec -T postgres \
        psql -U postgres -d taxonomy_kb -c "SELECT 1;" > /dev/null 2>&1; then
        log_success "Database connection is working"
    else
        log_error "Database connection failed"
        return 1
    fi
    
    # Check database size
    local db_size
    db_size=$(docker-compose -f "$COMPOSE_FILE" exec -T postgres \
        psql -U postgres -d taxonomy_kb -t -c "SELECT pg_size_pretty(pg_database_size('taxonomy_kb'));" | tr -d ' ')
    log_info "Database size: $db_size"
    
    # Check active connections
    local active_connections
    active_connections=$(docker-compose -f "$COMPOSE_FILE" exec -T postgres \
        psql -U postgres -d taxonomy_kb -t -c "SELECT count(*) FROM pg_stat_activity WHERE datname='taxonomy_kb';" | tr -d ' ')
    log_info "Active database connections: $active_connections"
}

# Check Redis connectivity
check_redis() {
    log_info "Checking Redis connectivity..."
    
    cd "$PROJECT_ROOT"
    
    # Check if Redis container is running
    if ! docker-compose -f "$COMPOSE_FILE" ps redis | grep -q "Up"; then
        log_error "Redis container is not running"
        return 1
    fi
    
    # Test Redis connection
    if docker-compose -f "$COMPOSE_FILE" exec -T redis redis-cli ping | grep -q "PONG"; then
        log_success "Redis connection is working"
    else
        log_error "Redis connection failed"
        return 1
    fi
    
    # Check Redis memory usage
    local memory_info
    memory_info=$(docker-compose -f "$COMPOSE_FILE" exec -T redis redis-cli info memory | grep used_memory_human)
    log_info "Redis memory usage: $memory_info"
    
    # Check Redis key count
    local key_count
    key_count=$(docker-compose -f "$COMPOSE_FILE" exec -T redis redis-cli dbsize)
    log_info "Redis key count: $key_count"
}

# Check monitoring services
check_monitoring() {
    log_info "Checking monitoring services..."
    
    # Check Prometheus
    if check_http_endpoint "$PROMETHEUS_ENDPOINT/-/healthy" "Prometheus"; then
        log_success "Prometheus is healthy"
        
        # Check if Prometheus is scraping targets
        local targets_response
        targets_response=$(curl -s "$PROMETHEUS_ENDPOINT/api/v1/targets" 2>/dev/null)
        if echo "$targets_response" | grep -q '"status":"success"'; then
            log_success "Prometheus targets are being scraped"
        else
            log_warning "Prometheus targets may have issues"
        fi
    else
        log_error "Prometheus health check failed"
        return 1
    fi
    
    # Check Grafana
    if check_http_endpoint "$GRAFANA_ENDPOINT/api/health" "Grafana"; then
        log_success "Grafana is healthy"
    else
        log_warning "Grafana health check failed"
    fi
}

# Check system resources
check_system_resources() {
    log_info "Checking system resources..."
    
    # Check disk space
    local disk_usage
    disk_usage=$(df -h "$PROJECT_ROOT" | awk 'NR==2 {print $5}' | sed 's/%//')
    log_info "Disk usage: ${disk_usage}%"
    
    if [[ $disk_usage -gt 80 ]]; then
        log_warning "Disk usage is high: ${disk_usage}%"
    else
        log_success "Disk usage is acceptable: ${disk_usage}%"
    fi
    
    # Check memory usage
    if command -v free &> /dev/null; then
        local memory_usage
        memory_usage=$(free | awk 'NR==2{printf "%.1f", $3*100/$2}')
        log_info "Memory usage: ${memory_usage}%"
        
        if (( $(echo "$memory_usage > 80" | bc -l) )); then
            log_warning "Memory usage is high: ${memory_usage}%"
        else
            log_success "Memory usage is acceptable: ${memory_usage}%"
        fi
    fi
    
    # Check load average
    if command -v uptime &> /dev/null; then
        local load_avg
        load_avg=$(uptime | awk -F'load average:' '{print $2}')
        log_info "Load average:$load_avg"
    fi
}

# Check application-specific metrics
check_application_metrics() {
    log_info "Checking application-specific metrics..."
    
    # Check if metrics endpoint is available
    if check_http_endpoint "$API_ENDPOINT/metrics" "Metrics Endpoint"; then
        log_success "Metrics endpoint is accessible"
        
        # Get some basic metrics
        local metrics_response
        metrics_response=$(curl -s "$API_ENDPOINT/metrics" 2>/dev/null)
        
        # Check for specific metrics
        if echo "$metrics_response" | grep -q "http_requests_total"; then
            log_success "HTTP request metrics are available"
        else
            log_warning "HTTP request metrics not found"
        fi
        
        if echo "$metrics_response" | grep -q "taxonomy_queries_total"; then
            log_success "Taxonomy query metrics are available"
        else
            log_warning "Taxonomy query metrics not found"
        fi
    else
        log_warning "Metrics endpoint is not accessible"
    fi
}

# Generate health report
generate_health_report() {
    local report_file="${PROJECT_ROOT}/logs/health-report-$(date +%Y%m%d_%H%M%S).json"
    
    log_info "Generating health report..."
    
    # Create logs directory if it doesn't exist
    mkdir -p "${PROJECT_ROOT}/logs"
    
    # Generate JSON report
    cat > "$report_file" << EOF
{
    "timestamp": "$(date -u +%Y-%m-%dT%H:%M:%SZ)",
    "environment": "${APP_ENV:-production}",
    "checks": {
        "containers": $(check_containers &>/dev/null && echo "true" || echo "false"),
        "api": $(check_api_health &>/dev/null && echo "true" || echo "false"),
        "database": $(check_database &>/dev/null && echo "true" || echo "false"),
        "redis": $(check_redis &>/dev/null && echo "true" || echo "false"),
        "monitoring": $(check_monitoring &>/dev/null && echo "true" || echo "false")
    },
    "system": {
        "disk_usage_percent": $(df "$PROJECT_ROOT" | awk 'NR==2 {print $5}' | sed 's/%//'),
        "uptime": "$(uptime | awk -F'up ' '{print $2}' | awk -F',' '{print $1}')"
    }
}
EOF
    
    log_success "Health report generated: $report_file"
}

# Main health check function
main() {
    log_info "Starting comprehensive health check..."
    log_info "Timestamp: $(date)"
    
    local overall_health=true
    
    # Run all health checks
    if ! check_containers; then
        overall_health=false
    fi
    
    if ! check_api_health; then
        overall_health=false
    fi
    
    if ! check_database; then
        overall_health=false
    fi
    
    if ! check_redis; then
        overall_health=false
    fi
    
    if ! check_monitoring; then
        overall_health=false
    fi
    
    check_system_resources
    check_application_metrics
    
    # Generate report
    generate_health_report
    
    # Summary
    echo ""
    log_info "Health Check Summary"
    log_info "===================="
    
    if [[ "$overall_health" == true ]]; then
        log_success "Overall system health: HEALTHY"
        exit 0
    else
        log_error "Overall system health: UNHEALTHY"
        exit 1
    fi
}

# Handle script arguments
case "${1:-check}" in
    "check")
        main
        ;;
    "api")
        check_api_health
        ;;
    "database")
        check_database
        ;;
    "redis")
        check_redis
        ;;
    "monitoring")
        check_monitoring
        ;;
    "containers")
        check_containers
        ;;
    "resources")
        check_system_resources
        ;;
    "report")
        generate_health_report
        ;;
    *)
        echo "Usage: $0 {check|api|database|redis|monitoring|containers|resources|report}"
        echo ""
        echo "Commands:"
        echo "  check      - Run all health checks (default)"
        echo "  api        - Check API health only"
        echo "  database   - Check database connectivity only"
        echo "  redis      - Check Redis connectivity only"
        echo "  monitoring - Check monitoring services only"
        echo "  containers - Check Docker containers only"
        echo "  resources  - Check system resources only"
        echo "  report     - Generate health report only"
        exit 1
        ;;
esac