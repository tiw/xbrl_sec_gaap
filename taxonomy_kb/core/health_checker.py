"""
System health checker and auto-recovery functionality.
"""

import asyncio
import logging
import time
from typing import Dict, List, Optional, Callable, Any
from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import Enum
import psutil
import threading

logger = logging.getLogger(__name__)


class HealthStatus(Enum):
    """Health check status levels."""
    HEALTHY = "healthy"
    WARNING = "warning"
    CRITICAL = "critical"
    UNKNOWN = "unknown"


@dataclass
class HealthCheckResult:
    """Result of a health check."""
    name: str
    status: HealthStatus
    message: str
    timestamp: datetime
    response_time_ms: float
    metadata: Dict[str, Any] = None


@dataclass
class RecoveryAction:
    """Recovery action configuration."""
    name: str
    condition: Callable[[HealthCheckResult], bool]
    action: Callable[[], bool]
    max_attempts: int = 3
    cooldown_seconds: int = 60


class HealthChecker:
    """
    System health checker with auto-recovery capabilities.
    Monitors various system components and triggers recovery actions when needed.
    """
    
    def __init__(self):
        self.health_checks: Dict[str, Callable[[], HealthCheckResult]] = {}
        self.recovery_actions: List[RecoveryAction] = []
        self.check_results: Dict[str, HealthCheckResult] = {}
        self.recovery_attempts: Dict[str, Dict[str, int]] = {}
        self.last_recovery_time: Dict[str, datetime] = {}
        self._monitoring_active = False
        self._monitor_thread: Optional[threading.Thread] = None
        self._lock = threading.RLock()
        
        # Default health checks
        self._register_default_checks()
        
    def _register_default_checks(self):
        """Register default system health checks."""
        self.register_health_check("system_resources", self._check_system_resources)
        self.register_health_check("memory_usage", self._check_memory_usage)
        self.register_health_check("disk_space", self._check_disk_space)
        self.register_health_check("database_connection", self._check_database_connection)
        
    def register_health_check(self, name: str, check_func: Callable[[], HealthCheckResult]):
        """Register a new health check."""
        self.health_checks[name] = check_func
        logger.info(f"Registered health check: {name}")
        
    def register_recovery_action(self, action: RecoveryAction):
        """Register a recovery action."""
        self.recovery_actions.append(action)
        logger.info(f"Registered recovery action: {action.name}")
        
    def start_monitoring(self, check_interval_seconds: int = 30):
        """Start continuous health monitoring."""
        if self._monitoring_active:
            return
            
        self._monitoring_active = True
        self._monitor_thread = threading.Thread(
            target=self._monitor_health,
            args=(check_interval_seconds,),
            daemon=True
        )
        self._monitor_thread.start()
        logger.info("Health monitoring started")
        
    def stop_monitoring(self):
        """Stop continuous health monitoring."""
        self._monitoring_active = False
        if self._monitor_thread:
            self._monitor_thread.join(timeout=10)
        logger.info("Health monitoring stopped")
        
    def _monitor_health(self, check_interval_seconds: int):
        """Background thread for continuous health monitoring."""
        while self._monitoring_active:
            try:
                self.run_all_checks()
                self._trigger_recovery_actions()
            except Exception as e:
                logger.error(f"Error during health monitoring: {e}")
                
            time.sleep(check_interval_seconds)
            
    def run_all_checks(self) -> Dict[str, HealthCheckResult]:
        """Run all registered health checks."""
        results = {}
        
        for name, check_func in self.health_checks.items():
            try:
                start_time = time.time()
                result = check_func()
                result.response_time_ms = (time.time() - start_time) * 1000
                result.timestamp = datetime.now()
                results[name] = result
                
                with self._lock:
                    self.check_results[name] = result
                    
            except Exception as e:
                error_result = HealthCheckResult(
                    name=name,
                    status=HealthStatus.CRITICAL,
                    message=f"Health check failed: {str(e)}",
                    timestamp=datetime.now(),
                    response_time_ms=0.0
                )
                results[name] = error_result
                
                with self._lock:
                    self.check_results[name] = error_result
                    
                logger.error(f"Health check '{name}' failed: {e}")
                
        return results
        
    def get_overall_health(self) -> HealthStatus:
        """Get overall system health status."""
        with self._lock:
            if not self.check_results:
                return HealthStatus.UNKNOWN
                
            statuses = [result.status for result in self.check_results.values()]
            
            if HealthStatus.CRITICAL in statuses:
                return HealthStatus.CRITICAL
            elif HealthStatus.WARNING in statuses:
                return HealthStatus.WARNING
            elif all(status == HealthStatus.HEALTHY for status in statuses):
                return HealthStatus.HEALTHY
            else:
                return HealthStatus.UNKNOWN
                
    def get_health_report(self) -> Dict[str, Any]:
        """Get comprehensive health report."""
        with self._lock:
            overall_status = self.get_overall_health()
            
            return {
                'overall_status': overall_status.value,
                'timestamp': datetime.now().isoformat(),
                'checks': {
                    name: {
                        'status': result.status.value,
                        'message': result.message,
                        'response_time_ms': result.response_time_ms,
                        'timestamp': result.timestamp.isoformat(),
                        'metadata': result.metadata or {}
                    }
                    for name, result in self.check_results.items()
                },
                'recovery_attempts': dict(self.recovery_attempts)
            }
    
    def check_system_health(self) -> Dict[str, Any]:
        """Check system health and return status (alias for get_health_report for compatibility)."""
        # Run all checks first
        self.run_all_checks()
        
        # Get the health report
        report = self.get_health_report()
        
        # Return simplified format for compatibility
        return {
            'status': report['overall_status'],
            'timestamp': report['timestamp'],
            'components': report['checks'],
            'recovery_attempts': report['recovery_attempts']
        }
            
    def _trigger_recovery_actions(self):
        """Trigger recovery actions based on health check results."""
        with self._lock:
            current_results = dict(self.check_results)
            
        for action in self.recovery_actions:
            # Check if any health check result matches the recovery condition
            for result in current_results.values():
                if action.condition(result):
                    self._execute_recovery_action(action, result)
                    break
                    
    def _execute_recovery_action(self, action: RecoveryAction, trigger_result: HealthCheckResult):
        """Execute a recovery action if conditions are met."""
        now = datetime.now()
        
        # Check cooldown period
        last_recovery = self.last_recovery_time.get(action.name)
        if last_recovery and (now - last_recovery).total_seconds() < action.cooldown_seconds:
            return
            
        # Check attempt limits
        attempts_key = f"{action.name}_{trigger_result.name}"
        current_attempts = self.recovery_attempts.get(action.name, {}).get(trigger_result.name, 0)
        
        if current_attempts >= action.max_attempts:
            logger.warning(
                f"Recovery action '{action.name}' has exceeded max attempts ({action.max_attempts}) "
                f"for trigger '{trigger_result.name}'"
            )
            return
            
        logger.info(f"Executing recovery action: {action.name} (attempt {current_attempts + 1})")
        
        try:
            success = action.action()
            
            # Update attempt counter
            if action.name not in self.recovery_attempts:
                self.recovery_attempts[action.name] = {}
            self.recovery_attempts[action.name][trigger_result.name] = current_attempts + 1
            
            # Update last recovery time
            self.last_recovery_time[action.name] = now
            
            if success:
                logger.info(f"Recovery action '{action.name}' completed successfully")
                # Reset attempt counter on success
                self.recovery_attempts[action.name][trigger_result.name] = 0
            else:
                logger.warning(f"Recovery action '{action.name}' failed")
                
        except Exception as e:
            logger.error(f"Error executing recovery action '{action.name}': {e}")
            
    # Default health check implementations
    
    def _check_system_resources(self) -> HealthCheckResult:
        """Check overall system resource usage."""
        try:
            cpu_percent = psutil.cpu_percent(interval=1)
            memory = psutil.virtual_memory()
            
            if cpu_percent > 90 or memory.percent > 90:
                status = HealthStatus.CRITICAL
                message = f"High resource usage: CPU {cpu_percent:.1f}%, Memory {memory.percent:.1f}%"
            elif cpu_percent > 70 or memory.percent > 70:
                status = HealthStatus.WARNING
                message = f"Moderate resource usage: CPU {cpu_percent:.1f}%, Memory {memory.percent:.1f}%"
            else:
                status = HealthStatus.HEALTHY
                message = f"Normal resource usage: CPU {cpu_percent:.1f}%, Memory {memory.percent:.1f}%"
                
            return HealthCheckResult(
                name="system_resources",
                status=status,
                message=message,
                timestamp=datetime.now(),
                response_time_ms=0.0,
                metadata={
                    'cpu_percent': cpu_percent,
                    'memory_percent': memory.percent,
                    'memory_available_mb': memory.available / (1024 * 1024)
                }
            )
            
        except Exception as e:
            return HealthCheckResult(
                name="system_resources",
                status=HealthStatus.CRITICAL,
                message=f"Failed to check system resources: {str(e)}",
                timestamp=datetime.now(),
                response_time_ms=0.0
            )
            
    def _check_memory_usage(self) -> HealthCheckResult:
        """Check memory usage specifically."""
        try:
            memory = psutil.virtual_memory()
            process = psutil.Process()
            process_memory_mb = process.memory_info().rss / (1024 * 1024)
            
            if process_memory_mb > 2048:  # 2GB threshold
                status = HealthStatus.CRITICAL
                message = f"High process memory usage: {process_memory_mb:.1f}MB"
            elif process_memory_mb > 1024:  # 1GB threshold
                status = HealthStatus.WARNING
                message = f"Moderate process memory usage: {process_memory_mb:.1f}MB"
            else:
                status = HealthStatus.HEALTHY
                message = f"Normal process memory usage: {process_memory_mb:.1f}MB"
                
            return HealthCheckResult(
                name="memory_usage",
                status=status,
                message=message,
                timestamp=datetime.now(),
                response_time_ms=0.0,
                metadata={
                    'process_memory_mb': process_memory_mb,
                    'system_memory_percent': memory.percent,
                    'system_memory_available_mb': memory.available / (1024 * 1024)
                }
            )
            
        except Exception as e:
            return HealthCheckResult(
                name="memory_usage",
                status=HealthStatus.CRITICAL,
                message=f"Failed to check memory usage: {str(e)}",
                timestamp=datetime.now(),
                response_time_ms=0.0
            )
            
    def _check_disk_space(self) -> HealthCheckResult:
        """Check available disk space."""
        try:
            disk = psutil.disk_usage('/')
            
            if disk.percent > 90:
                status = HealthStatus.CRITICAL
                message = f"Critical disk usage: {disk.percent:.1f}%"
            elif disk.percent > 80:
                status = HealthStatus.WARNING
                message = f"High disk usage: {disk.percent:.1f}%"
            else:
                status = HealthStatus.HEALTHY
                message = f"Normal disk usage: {disk.percent:.1f}%"
                
            return HealthCheckResult(
                name="disk_space",
                status=status,
                message=message,
                timestamp=datetime.now(),
                response_time_ms=0.0,
                metadata={
                    'disk_percent': disk.percent,
                    'disk_free_gb': disk.free / (1024 * 1024 * 1024),
                    'disk_total_gb': disk.total / (1024 * 1024 * 1024)
                }
            )
            
        except Exception as e:
            return HealthCheckResult(
                name="disk_space",
                status=HealthStatus.CRITICAL,
                message=f"Failed to check disk space: {str(e)}",
                timestamp=datetime.now(),
                response_time_ms=0.0
            )
            
    def _check_database_connection(self) -> HealthCheckResult:
        """Check database connection health."""
        try:
            # This would typically test the actual database connection
            # For now, we'll simulate a basic connectivity check
            
            # Import here to avoid circular dependencies
            from ..storage.knowledge_graph_db import KnowledgeGraphDB
            
            # Simple connectivity test
            db = KnowledgeGraphDB()
            test_result = db.health_check() if hasattr(db, 'health_check') else True
            
            if test_result:
                status = HealthStatus.HEALTHY
                message = "Database connection healthy"
            else:
                status = HealthStatus.CRITICAL
                message = "Database connection failed"
                
            return HealthCheckResult(
                name="database_connection",
                status=status,
                message=message,
                timestamp=datetime.now(),
                response_time_ms=0.0
            )
            
        except Exception as e:
            return HealthCheckResult(
                name="database_connection",
                status=HealthStatus.CRITICAL,
                message=f"Database connection check failed: {str(e)}",
                timestamp=datetime.now(),
                response_time_ms=0.0
            )


# Global health checker instance
health_checker = HealthChecker()