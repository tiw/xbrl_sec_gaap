#!/usr/bin/env python3
"""
Configuration Manager for Taxonomy Knowledge Base
Handles environment-specific configuration loading and validation.
"""

import os
import sys
from pathlib import Path
from typing import Dict, Any, Optional
from dataclasses import dataclass
import logging
from dotenv import load_dotenv

logger = logging.getLogger(__name__)

@dataclass
class DatabaseConfig:
    url: str
    password: Optional[str] = None
    pool_size: int = 10
    max_overflow: int = 20

@dataclass
class RedisConfig:
    url: str
    password: Optional[str] = None
    max_connections: int = 10

@dataclass
class APIConfig:
    host: str = "0.0.0.0"
    port: int = 8000
    workers: int = 1
    timeout: int = 30
    cors_origins: list = None

@dataclass
class SecurityConfig:
    secret_key: str
    jwt_secret_key: str
    ssl_enabled: bool = False
    ssl_cert_path: Optional[str] = None
    ssl_key_path: Optional[str] = None

@dataclass
class MonitoringConfig:
    prometheus_enabled: bool = False
    prometheus_port: int = 8001
    grafana_password: Optional[str] = None

@dataclass
class PerformanceConfig:
    max_query_results: int = 1000
    cache_ttl: int = 3600
    query_timeout: int = 30

@dataclass
class BackupConfig:
    enabled: bool = False
    schedule: str = "0 2 * * *"
    retention_days: int = 30
    s3_bucket: Optional[str] = None
    aws_access_key_id: Optional[str] = None
    aws_secret_access_key: Optional[str] = None
    aws_region: str = "us-east-1"

@dataclass
class LoggingConfig:
    level: str = "INFO"
    format: str = "text"
    file: Optional[str] = None
    max_size: str = "100MB"
    backup_count: int = 5

@dataclass
class AppConfig:
    env: str
    debug: bool
    database: DatabaseConfig
    redis: RedisConfig
    api: APIConfig
    security: SecurityConfig
    monitoring: MonitoringConfig
    performance: PerformanceConfig
    backup: BackupConfig
    logging: LoggingConfig

class ConfigManager:
    """Manages application configuration across different environments."""
    
    def __init__(self, env: Optional[str] = None):
        self.env = env or os.getenv("APP_ENV", "development")
        self.config_dir = Path(__file__).parent / "environments"
        self._config: Optional[AppConfig] = None
    
    def load_config(self) -> AppConfig:
        """Load configuration for the current environment."""
        if self._config is not None:
            return self._config
        
        # Load environment-specific .env file
        env_file = self.config_dir / f".env.{self.env}"
        if env_file.exists():
            load_dotenv(env_file)
            logger.info(f"Loaded configuration from {env_file}")
        else:
            logger.warning(f"Environment file {env_file} not found")
        
        # Build configuration
        self._config = self._build_config()
        self._validate_config()
        
        return self._config
    
    def _build_config(self) -> AppConfig:
        """Build configuration from environment variables."""
        return AppConfig(
            env=self.env,
            debug=self._get_bool("DEBUG", False),
            database=self._build_database_config(),
            redis=self._build_redis_config(),
            api=self._build_api_config(),
            security=self._build_security_config(),
            monitoring=self._build_monitoring_config(),
            performance=self._build_performance_config(),
            backup=self._build_backup_config(),
            logging=self._build_logging_config()
        )
    
    def _build_database_config(self) -> DatabaseConfig:
        """Build database configuration."""
        return DatabaseConfig(
            url=self._get_required("DATABASE_URL"),
            password=os.getenv("POSTGRES_PASSWORD"),
            pool_size=self._get_int("DB_POOL_SIZE", 10),
            max_overflow=self._get_int("DB_MAX_OVERFLOW", 20)
        )
    
    def _build_redis_config(self) -> RedisConfig:
        """Build Redis configuration."""
        return RedisConfig(
            url=self._get_required("REDIS_URL"),
            password=os.getenv("REDIS_PASSWORD"),
            max_connections=self._get_int("REDIS_MAX_CONNECTIONS", 10)
        )
    
    def _build_api_config(self) -> APIConfig:
        """Build API configuration."""
        cors_origins = os.getenv("CORS_ORIGINS", "[]")
        try:
            import json
            cors_list = json.loads(cors_origins)
        except (json.JSONDecodeError, TypeError):
            cors_list = ["*"]
        
        return APIConfig(
            host=os.getenv("API_HOST", "0.0.0.0"),
            port=self._get_int("API_PORT", 8000),
            workers=self._get_int("API_WORKERS", 1),
            timeout=self._get_int("API_TIMEOUT", 30),
            cors_origins=cors_list
        )
    
    def _build_security_config(self) -> SecurityConfig:
        """Build security configuration."""
        return SecurityConfig(
            secret_key=self._get_required("SECRET_KEY"),
            jwt_secret_key=self._get_required("JWT_SECRET_KEY"),
            ssl_enabled=self._get_bool("SSL_ENABLED", False),
            ssl_cert_path=os.getenv("SSL_CERT_PATH"),
            ssl_key_path=os.getenv("SSL_KEY_PATH")
        )
    
    def _build_monitoring_config(self) -> MonitoringConfig:
        """Build monitoring configuration."""
        return MonitoringConfig(
            prometheus_enabled=self._get_bool("PROMETHEUS_ENABLED", False),
            prometheus_port=self._get_int("PROMETHEUS_PORT", 8001),
            grafana_password=os.getenv("GRAFANA_PASSWORD")
        )
    
    def _build_performance_config(self) -> PerformanceConfig:
        """Build performance configuration."""
        return PerformanceConfig(
            max_query_results=self._get_int("MAX_QUERY_RESULTS", 1000),
            cache_ttl=self._get_int("CACHE_TTL", 3600),
            query_timeout=self._get_int("QUERY_TIMEOUT", 30)
        )
    
    def _build_backup_config(self) -> BackupConfig:
        """Build backup configuration."""
        return BackupConfig(
            enabled=self._get_bool("BACKUP_ENABLED", False),
            schedule=os.getenv("BACKUP_SCHEDULE", "0 2 * * *"),
            retention_days=self._get_int("BACKUP_RETENTION_DAYS", 30),
            s3_bucket=os.getenv("BACKUP_S3_BUCKET"),
            aws_access_key_id=os.getenv("AWS_ACCESS_KEY_ID"),
            aws_secret_access_key=os.getenv("AWS_SECRET_ACCESS_KEY"),
            aws_region=os.getenv("AWS_REGION", "us-east-1")
        )
    
    def _build_logging_config(self) -> LoggingConfig:
        """Build logging configuration."""
        return LoggingConfig(
            level=os.getenv("LOG_LEVEL", "INFO"),
            format=os.getenv("LOG_FORMAT", "text"),
            file=os.getenv("LOG_FILE"),
            max_size=os.getenv("LOG_MAX_SIZE", "100MB"),
            backup_count=self._get_int("LOG_BACKUP_COUNT", 5)
        )
    
    def _validate_config(self) -> None:
        """Validate the loaded configuration."""
        if not self._config:
            raise ValueError("Configuration not loaded")
        
        # Validate required fields
        required_fields = [
            (self._config.database.url, "DATABASE_URL"),
            (self._config.redis.url, "REDIS_URL"),
            (self._config.security.secret_key, "SECRET_KEY"),
            (self._config.security.jwt_secret_key, "JWT_SECRET_KEY")
        ]
        
        for value, field_name in required_fields:
            if not value:
                raise ValueError(f"Required configuration field {field_name} is missing")
        
        # Validate SSL configuration
        if self._config.security.ssl_enabled:
            if not self._config.security.ssl_cert_path or not self._config.security.ssl_key_path:
                raise ValueError("SSL enabled but certificate paths not provided")
        
        # Validate backup configuration
        if self._config.backup.enabled and self._config.backup.s3_bucket:
            if not self._config.backup.aws_access_key_id or not self._config.backup.aws_secret_access_key:
                raise ValueError("S3 backup enabled but AWS credentials not provided")
        
        logger.info(f"Configuration validated for environment: {self.env}")
    
    def _get_required(self, key: str) -> str:
        """Get a required environment variable."""
        value = os.getenv(key)
        if not value:
            raise ValueError(f"Required environment variable {key} is not set")
        return value
    
    def _get_int(self, key: str, default: int) -> int:
        """Get an integer environment variable with default."""
        try:
            return int(os.getenv(key, str(default)))
        except ValueError:
            logger.warning(f"Invalid integer value for {key}, using default: {default}")
            return default
    
    def _get_bool(self, key: str, default: bool) -> bool:
        """Get a boolean environment variable with default."""
        value = os.getenv(key, str(default)).lower()
        return value in ("true", "1", "yes", "on")
    
    def get_config(self) -> AppConfig:
        """Get the current configuration."""
        if self._config is None:
            return self.load_config()
        return self._config
    
    def reload_config(self) -> AppConfig:
        """Reload configuration from environment."""
        self._config = None
        return self.load_config()

# Global configuration manager instance
config_manager = ConfigManager()

def get_config() -> AppConfig:
    """Get the application configuration."""
    return config_manager.get_config()

if __name__ == "__main__":
    # CLI for configuration management
    import argparse
    
    parser = argparse.ArgumentParser(description="Configuration Manager")
    parser.add_argument("--env", help="Environment to load", default="development")
    parser.add_argument("--validate", action="store_true", help="Validate configuration")
    parser.add_argument("--show", action="store_true", help="Show configuration")
    
    args = parser.parse_args()
    
    try:
        manager = ConfigManager(args.env)
        config = manager.load_config()
        
        if args.validate:
            print(f"✓ Configuration for {args.env} is valid")
        
        if args.show:
            print(f"Configuration for {args.env}:")
            print(f"  Environment: {config.env}")
            print(f"  Debug: {config.debug}")
            print(f"  Database URL: {config.database.url}")
            print(f"  Redis URL: {config.redis.url}")
            print(f"  API Host: {config.api.host}:{config.api.port}")
            print(f"  Workers: {config.api.workers}")
            print(f"  SSL Enabled: {config.security.ssl_enabled}")
            print(f"  Monitoring: {config.monitoring.prometheus_enabled}")
            print(f"  Backup: {config.backup.enabled}")
    
    except Exception as e:
        print(f"✗ Configuration error: {e}")
        sys.exit(1)