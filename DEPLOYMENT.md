# Taxonomy Knowledge Base - Deployment Guide

This guide provides comprehensive instructions for deploying the Taxonomy Knowledge Base in production environments.

## Table of Contents

1. [Prerequisites](#prerequisites)
2. [Environment Configuration](#environment-configuration)
3. [Docker Deployment](#docker-deployment)
4. [CI/CD Pipeline](#cicd-pipeline)
5. [Monitoring and Alerting](#monitoring-and-alerting)
6. [Backup and Recovery](#backup-and-recovery)
7. [Security Considerations](#security-considerations)
8. [Troubleshooting](#troubleshooting)

## Prerequisites

### System Requirements

- **Operating System**: Linux (Ubuntu 20.04+ recommended)
- **CPU**: 4+ cores
- **Memory**: 8GB+ RAM
- **Storage**: 100GB+ SSD
- **Network**: Stable internet connection

### Software Dependencies

- Docker 20.10+
- Docker Compose 2.0+
- Git
- curl
- jq (optional, for JSON processing)

### Installation Commands

```bash
# Update system
sudo apt update && sudo apt upgrade -y

# Install Docker
curl -fsSL https://get.docker.com -o get-docker.sh
sudo sh get-docker.sh
sudo usermod -aG docker $USER

# Install Docker Compose
sudo curl -L "https://github.com/docker/compose/releases/latest/download/docker-compose-$(uname -s)-$(uname -m)" -o /usr/local/bin/docker-compose
sudo chmod +x /usr/local/bin/docker-compose

# Install additional tools
sudo apt install -y git curl jq
```

## Environment Configuration

### 1. Clone Repository

```bash
git clone <repository-url>
cd taxonomy-knowledge-base
```

### 2. Environment Setup

Choose your deployment environment and copy the appropriate configuration:

```bash
# For production
cp deployment/environments/.env.production .env

# For staging
cp deployment/environments/.env.staging .env

# For development
cp deployment/environments/.env.development .env
```

### 3. Configure Environment Variables

Edit the `.env` file and set the following required variables:

```bash
# Security (REQUIRED - Generate strong secrets)
SECRET_KEY=your-secret-key-here
JWT_SECRET_KEY=your-jwt-secret-here
POSTGRES_PASSWORD=your-postgres-password
GRAFANA_PASSWORD=your-grafana-password

# Optional: S3 Backup Configuration
BACKUP_S3_BUCKET=your-backup-bucket
AWS_ACCESS_KEY_ID=your-aws-access-key
AWS_SECRET_ACCESS_KEY=your-aws-secret-key

# Optional: SSL Configuration
SSL_ENABLED=true
SSL_CERT_PATH=/etc/nginx/ssl/cert.pem
SSL_KEY_PATH=/etc/nginx/ssl/key.pem
```

### 4. Generate Secrets

```bash
# Generate secure secrets
python3 -c "import secrets; print('SECRET_KEY=' + secrets.token_urlsafe(32))"
python3 -c "import secrets; print('JWT_SECRET_KEY=' + secrets.token_urlsafe(32))"
python3 -c "import secrets; print('POSTGRES_PASSWORD=' + secrets.token_urlsafe(16))"
```

## Docker Deployment

### 1. Quick Start

```bash
# Deploy with default configuration
./deployment/scripts/deploy.sh production

# Or deploy specific version
./deployment/scripts/deploy.sh production v1.0.0
```

### 2. Manual Deployment

```bash
# Pull latest images
docker-compose -f docker-compose.prod.yml pull

# Start services
docker-compose -f docker-compose.prod.yml up -d

# Check status
docker-compose -f docker-compose.prod.yml ps
```

### 3. Service URLs

After deployment, the following services will be available:

- **API**: http://localhost:8000
- **API Documentation**: http://localhost:8000/docs
- **Health Check**: http://localhost:8000/health
- **Prometheus**: http://localhost:9090
- **Grafana**: http://localhost:3000

### 4. Initial Setup

```bash
# Run health check
./deployment/scripts/health-check.sh

# Load initial data (if needed)
docker-compose -f docker-compose.prod.yml exec taxonomy-kb \
    python -m taxonomy_kb.cli load-data --source knowledge_base/
```

## CI/CD Pipeline

### GitHub Actions Setup

1. **Repository Secrets**: Configure the following secrets in your GitHub repository:

```
POSTGRES_PASSWORD
GRAFANA_PASSWORD
SECRET_KEY
JWT_SECRET_KEY
```

2. **Environment Protection**: Set up environment protection rules for `staging` and `production` environments.

3. **Deployment Triggers**:
   - Push to `develop` → Deploy to staging
   - Push to `main` → Deploy to production
   - Release creation → Build and tag release

### Manual Pipeline Trigger

```bash
# Trigger deployment via GitHub CLI
gh workflow run ci-cd.yml --ref main
```

## Monitoring and Alerting

### Prometheus Metrics

The application exposes metrics at `/metrics` endpoint:

- HTTP request metrics
- Database connection metrics
- Query performance metrics
- System resource metrics

### Grafana Dashboards

Access Grafana at http://localhost:3000:

- **Username**: admin
- **Password**: Set in `GRAFANA_PASSWORD` environment variable

Pre-configured dashboards include:
- API Performance Dashboard
- System Resources Dashboard
- Database Metrics Dashboard

### Alert Configuration

Alerts are configured in `deployment/alert_rules.yml`:

- High error rate (>5%)
- High response time (>1s)
- Service down
- High resource usage

### Setting Up Notifications

To configure Slack notifications:

1. Create a Slack webhook URL
2. Add webhook URL to environment configuration
3. Uncomment notification code in scripts

## Backup and Recovery

### Automated Backups

Backups are scheduled via cron:

```bash
# Add to crontab
0 2 * * * /path/to/project/deployment/scripts/backup.sh backup
```

### Manual Backup

```bash
# Create backup
./deployment/scripts/backup.sh backup

# List backups
./deployment/scripts/restore.sh list

# Verify backup
./deployment/scripts/backup.sh verify backup-name
```

### Restore from Backup

```bash
# Restore from local backup
./deployment/scripts/restore.sh restore taxonomy-kb-backup-20240101_020000

# Restore from S3 backup
./deployment/scripts/restore.sh download taxonomy-kb-backup-20240101_020000
./deployment/scripts/restore.sh restore taxonomy-kb-backup-20240101_020000
```

### S3 Backup Configuration

```bash
# Install AWS CLI
curl "https://awscli.amazonaws.com/awscli-exe-linux-x86_64.zip" -o "awscliv2.zip"
unzip awscliv2.zip
sudo ./aws/install

# Configure AWS credentials
aws configure
```

## Security Considerations

### SSL/TLS Configuration

1. **Obtain SSL Certificate**:
   ```bash
   # Using Let's Encrypt
   sudo apt install certbot
   sudo certbot certonly --standalone -d your-domain.com
   ```

2. **Configure SSL in nginx**:
   ```bash
   # Copy certificates
   sudo cp /etc/letsencrypt/live/your-domain.com/fullchain.pem deployment/ssl/cert.pem
   sudo cp /etc/letsencrypt/live/your-domain.com/privkey.pem deployment/ssl/key.pem
   
   # Update environment
   echo "SSL_ENABLED=true" >> .env
   ```

### Firewall Configuration

```bash
# Configure UFW firewall
sudo ufw enable
sudo ufw allow 22/tcp    # SSH
sudo ufw allow 80/tcp    # HTTP
sudo ufw allow 443/tcp   # HTTPS
sudo ufw deny 8000/tcp   # Block direct API access
sudo ufw deny 5432/tcp   # Block direct DB access
sudo ufw deny 6379/tcp   # Block direct Redis access
```

### Security Headers

Security headers are configured in nginx:
- X-Frame-Options: DENY
- X-Content-Type-Options: nosniff
- X-XSS-Protection: 1; mode=block
- Strict-Transport-Security

### Rate Limiting

API endpoints are rate-limited:
- General API: 10 requests/second
- Search API: 5 requests/second

## Troubleshooting

### Common Issues

1. **Service Won't Start**
   ```bash
   # Check logs
   docker-compose -f docker-compose.prod.yml logs taxonomy-kb
   
   # Check configuration
   python3 deployment/config_manager.py --env production --validate
   ```

2. **Database Connection Issues**
   ```bash
   # Check database status
   docker-compose -f docker-compose.prod.yml exec postgres pg_isready
   
   # Check database logs
   docker-compose -f docker-compose.prod.yml logs postgres
   ```

3. **High Memory Usage**
   ```bash
   # Check container stats
   docker stats
   
   # Restart services
   docker-compose -f docker-compose.prod.yml restart
   ```

4. **SSL Certificate Issues**
   ```bash
   # Check certificate validity
   openssl x509 -in deployment/ssl/cert.pem -text -noout
   
   # Renew Let's Encrypt certificate
   sudo certbot renew
   ```

### Health Checks

```bash
# Comprehensive health check
./deployment/scripts/health-check.sh

# Individual component checks
./deployment/scripts/health-check.sh api
./deployment/scripts/health-check.sh database
./deployment/scripts/health-check.sh redis
```

### Log Analysis

```bash
# Application logs
docker-compose -f docker-compose.prod.yml logs -f taxonomy-kb

# Nginx access logs
docker-compose -f docker-compose.prod.yml exec nginx tail -f /var/log/nginx/access.log

# System logs
journalctl -u docker -f
```

### Performance Tuning

1. **Database Optimization**:
   ```sql
   -- Connect to database
   docker-compose -f docker-compose.prod.yml exec postgres psql -U postgres -d taxonomy_kb
   
   -- Check slow queries
   SELECT query, mean_time, calls FROM pg_stat_statements ORDER BY mean_time DESC LIMIT 10;
   ```

2. **Redis Optimization**:
   ```bash
   # Check Redis memory usage
   docker-compose -f docker-compose.prod.yml exec redis redis-cli info memory
   
   # Monitor Redis commands
   docker-compose -f docker-compose.prod.yml exec redis redis-cli monitor
   ```

### Rollback Procedure

```bash
# Automatic rollback (if health checks fail)
./deployment/scripts/deploy.sh production

# Manual rollback
./deployment/scripts/deploy.sh rollback

# Rollback to specific backup
./deployment/scripts/restore.sh restore backup-name --yes
```

## Maintenance

### Regular Maintenance Tasks

1. **Weekly**:
   - Review monitoring dashboards
   - Check backup integrity
   - Update system packages

2. **Monthly**:
   - Rotate logs
   - Clean up old Docker images
   - Review security updates

3. **Quarterly**:
   - Update application dependencies
   - Review and update SSL certificates
   - Conduct disaster recovery testing

### Maintenance Commands

```bash
# Clean up Docker resources
docker system prune -a

# Update system packages
sudo apt update && sudo apt upgrade -y

# Rotate logs
sudo logrotate -f /etc/logrotate.conf

# Check disk usage
df -h
du -sh /var/lib/docker/
```

## Support

For additional support:

1. Check the application logs
2. Review monitoring dashboards
3. Run health checks
4. Consult the troubleshooting section
5. Contact the development team

---

**Note**: This deployment guide assumes a production environment. For development or testing, adjust the configuration accordingly and consider using the development environment settings.