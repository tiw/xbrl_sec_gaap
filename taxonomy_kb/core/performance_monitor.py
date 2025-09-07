"""
Performance monitoring system for tracking query response times and resource usage.
"""

import time
import psutil
import threading
from typing import Dict, List, Optional, Any, Callable
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from collections import defaultdict, deque
import statistics
import logging
from contextlib import contextmanager

logger = logging.getLogger(__name__)


@dataclass
class QueryMetrics:
    """Metrics for a single query execution."""
    query_id: str
    query_type: str
    start_time: datetime
    end_time: datetime
    duration_ms: float
    memory_usage_mb: float
    cpu_usage_percent: float
    cache_hit: bool
    result_count: int
    error: Optional[str] = None


@dataclass
class SystemMetrics:
    """System-wide performance metrics."""
    timestamp: datetime
    cpu_usage_percent: float
    memory_usage_mb: float
    memory_usage_percent: float
    disk_usage_percent: float
    active_connections: int
    query_queue_size: int


@dataclass
class PerformanceStats:
    """Aggregated performance statistics."""
    total_queries: int = 0
    avg_response_time_ms: float = 0.0
    p95_response_time_ms: float = 0.0
    p99_response_time_ms: float = 0.0
    cache_hit_rate: float = 0.0
    error_rate: float = 0.0
    queries_per_second: float = 0.0
    peak_memory_mb: float = 0.0
    peak_cpu_percent: float = 0.0


class PerformanceMonitor:
    """
    Monitors system performance and query metrics.
    Tracks response times, resource usage, and provides performance analytics.
    """
    
    def __init__(self, max_metrics_history: int = 10000):
        self.max_metrics_history = max_metrics_history
        self.query_metrics: deque = deque(maxlen=max_metrics_history)
        self.system_metrics: deque = deque(maxlen=max_metrics_history)
        self.active_queries: Dict[str, QueryMetrics] = {}
        self.query_type_stats: Dict[str, List[float]] = defaultdict(list)
        self._lock = threading.RLock()
        self._monitoring_active = False
        self._monitor_thread: Optional[threading.Thread] = None
        
        # Performance thresholds
        self.slow_query_threshold_ms = 1000
        self.high_memory_threshold_mb = 1024
        self.high_cpu_threshold_percent = 80
        
    def start_monitoring(self, interval_seconds: int = 5):
        """Start continuous system monitoring."""
        if self._monitoring_active:
            return
            
        self._monitoring_active = True
        self._monitor_thread = threading.Thread(
            target=self._monitor_system_metrics,
            args=(interval_seconds,),
            daemon=True
        )
        self._monitor_thread.start()
        logger.info("Performance monitoring started")
        
    def stop_monitoring(self):
        """Stop continuous system monitoring."""
        self._monitoring_active = False
        if self._monitor_thread:
            self._monitor_thread.join(timeout=5)
        logger.info("Performance monitoring stopped")
        
    def _monitor_system_metrics(self, interval_seconds: int):
        """Background thread for collecting system metrics."""
        while self._monitoring_active:
            try:
                metrics = self._collect_system_metrics()
                with self._lock:
                    self.system_metrics.append(metrics)
                    
                # Check for performance alerts
                self._check_performance_alerts(metrics)
                
            except Exception as e:
                logger.error(f"Error collecting system metrics: {e}")
                
            time.sleep(interval_seconds)
            
    def _collect_system_metrics(self) -> SystemMetrics:
        """Collect current system performance metrics."""
        cpu_percent = psutil.cpu_percent(interval=1)
        memory = psutil.virtual_memory()
        disk = psutil.disk_usage('/')
        
        return SystemMetrics(
            timestamp=datetime.now(),
            cpu_usage_percent=cpu_percent,
            memory_usage_mb=memory.used / (1024 * 1024),
            memory_usage_percent=memory.percent,
            disk_usage_percent=disk.percent,
            active_connections=len(self.active_queries),
            query_queue_size=0  # Will be updated by query engine
        )
        
    def _check_performance_alerts(self, metrics: SystemMetrics):
        """Check for performance threshold violations."""
        if metrics.cpu_usage_percent > self.high_cpu_threshold_percent:
            logger.warning(f"High CPU usage detected: {metrics.cpu_usage_percent:.1f}%")
            
        if metrics.memory_usage_mb > self.high_memory_threshold_mb:
            logger.warning(f"High memory usage detected: {metrics.memory_usage_mb:.1f}MB")
            
    @contextmanager
    def track_query(self, query_id: str, query_type: str):
        """Context manager for tracking query performance."""
        start_time = datetime.now()
        start_memory = psutil.Process().memory_info().rss / (1024 * 1024)
        start_cpu = psutil.cpu_percent()
        
        query_metrics = QueryMetrics(
            query_id=query_id,
            query_type=query_type,
            start_time=start_time,
            end_time=start_time,  # Will be updated
            duration_ms=0.0,
            memory_usage_mb=start_memory,
            cpu_usage_percent=start_cpu,
            cache_hit=False,
            result_count=0
        )
        
        with self._lock:
            self.active_queries[query_id] = query_metrics
            
        try:
            yield query_metrics
            
        except Exception as e:
            query_metrics.error = str(e)
            raise
            
        finally:
            end_time = datetime.now()
            end_memory = psutil.Process().memory_info().rss / (1024 * 1024)
            end_cpu = psutil.cpu_percent()
            
            query_metrics.end_time = end_time
            query_metrics.duration_ms = (end_time - start_time).total_seconds() * 1000
            query_metrics.memory_usage_mb = end_memory - start_memory
            query_metrics.cpu_usage_percent = end_cpu - start_cpu
            
            with self._lock:
                self.active_queries.pop(query_id, None)
                self.query_metrics.append(query_metrics)
                self.query_type_stats[query_type].append(query_metrics.duration_ms)
                
            # Log slow queries
            if query_metrics.duration_ms > self.slow_query_threshold_ms:
                logger.warning(
                    f"Slow query detected: {query_id} ({query_type}) "
                    f"took {query_metrics.duration_ms:.1f}ms"
                )
                
    def get_performance_stats(self, time_window_minutes: int = 60) -> PerformanceStats:
        """Get aggregated performance statistics for the specified time window."""
        cutoff_time = datetime.now() - timedelta(minutes=time_window_minutes)
        
        with self._lock:
            recent_queries = [
                m for m in self.query_metrics 
                if m.start_time >= cutoff_time
            ]
            
        if not recent_queries:
            return PerformanceStats()
            
        durations = [q.duration_ms for q in recent_queries]
        cache_hits = sum(1 for q in recent_queries if q.cache_hit)
        errors = sum(1 for q in recent_queries if q.error)
        
        # Calculate time-based QPS
        time_span_seconds = time_window_minutes * 60
        qps = len(recent_queries) / time_span_seconds if time_span_seconds > 0 else 0
        
        # Get peak resource usage
        recent_system_metrics = [
            m for m in self.system_metrics 
            if m.timestamp >= cutoff_time
        ]
        
        peak_memory = max((m.memory_usage_mb for m in recent_system_metrics), default=0)
        peak_cpu = max((m.cpu_usage_percent for m in recent_system_metrics), default=0)
        
        return PerformanceStats(
            total_queries=len(recent_queries),
            avg_response_time_ms=statistics.mean(durations) if durations else 0,
            p95_response_time_ms=self._percentile(durations, 95) if durations else 0,
            p99_response_time_ms=self._percentile(durations, 99) if durations else 0,
            cache_hit_rate=cache_hits / len(recent_queries) if recent_queries else 0,
            error_rate=errors / len(recent_queries) if recent_queries else 0,
            queries_per_second=qps,
            peak_memory_mb=peak_memory,
            peak_cpu_percent=peak_cpu
        )
        
    def get_query_type_stats(self, query_type: str, time_window_minutes: int = 60) -> Dict[str, float]:
        """Get performance statistics for a specific query type."""
        cutoff_time = datetime.now() - timedelta(minutes=time_window_minutes)
        
        with self._lock:
            recent_queries = [
                m for m in self.query_metrics 
                if m.query_type == query_type and m.start_time >= cutoff_time
            ]
            
        if not recent_queries:
            return {}
            
        durations = [q.duration_ms for q in recent_queries]
        
        return {
            'count': len(recent_queries),
            'avg_duration_ms': statistics.mean(durations),
            'min_duration_ms': min(durations),
            'max_duration_ms': max(durations),
            'p95_duration_ms': self._percentile(durations, 95),
            'p99_duration_ms': self._percentile(durations, 99)
        }
        
    def get_slow_queries(self, limit: int = 10, time_window_minutes: int = 60) -> List[QueryMetrics]:
        """Get the slowest queries within the time window."""
        cutoff_time = datetime.now() - timedelta(minutes=time_window_minutes)
        
        with self._lock:
            recent_queries = [
                m for m in self.query_metrics 
                if m.start_time >= cutoff_time
            ]
            
        return sorted(recent_queries, key=lambda x: x.duration_ms, reverse=True)[:limit]
        
    def get_current_system_status(self) -> Dict[str, Any]:
        """Get current system status and health indicators."""
        with self._lock:
            latest_system_metrics = self.system_metrics[-1] if self.system_metrics else None
            active_query_count = len(self.active_queries)
            
        if not latest_system_metrics:
            return {'status': 'no_data'}
            
        # Determine system health
        health_status = 'healthy'
        if (latest_system_metrics.cpu_usage_percent > self.high_cpu_threshold_percent or
            latest_system_metrics.memory_usage_mb > self.high_memory_threshold_mb):
            health_status = 'warning'
            
        if (latest_system_metrics.cpu_usage_percent > 95 or
            latest_system_metrics.memory_usage_percent > 95):
            health_status = 'critical'
            
        return {
            'status': health_status,
            'timestamp': latest_system_metrics.timestamp.isoformat(),
            'cpu_usage_percent': latest_system_metrics.cpu_usage_percent,
            'memory_usage_mb': latest_system_metrics.memory_usage_mb,
            'memory_usage_percent': latest_system_metrics.memory_usage_percent,
            'disk_usage_percent': latest_system_metrics.disk_usage_percent,
            'active_queries': active_query_count,
            'total_queries_tracked': len(self.query_metrics)
        }
        
    def get_metrics(self, time_window_minutes: int = 60) -> Dict[str, Any]:
        """Get comprehensive performance metrics."""
        stats = self.get_performance_stats(time_window_minutes)
        system_status = self.get_current_system_status()
        
        return {
            'avg_query_time': stats.avg_response_time_ms / 1000.0,  # Convert to seconds
            'p95_query_time': stats.p95_response_time_ms / 1000.0,
            'p99_query_time': stats.p99_response_time_ms / 1000.0,
            'cache_hit_rate': stats.cache_hit_rate,
            'error_rate': stats.error_rate,
            'queries_per_second': stats.queries_per_second,
            'total_queries': stats.total_queries,
            'peak_memory_mb': stats.peak_memory_mb,
            'peak_cpu_percent': stats.peak_cpu_percent,
            'current_cpu_percent': system_status.get('cpu_usage_percent', 0),
            'current_memory_mb': system_status.get('memory_usage_mb', 0),
            'active_queries': system_status.get('active_queries', 0),
            'system_status': system_status.get('status', 'unknown')
        }
    
    @staticmethod
    def _percentile(data: List[float], percentile: int) -> float:
        """Calculate percentile value from a list of numbers."""
        if not data:
            return 0.0
        sorted_data = sorted(data)
        index = (percentile / 100) * (len(sorted_data) - 1)
        if index.is_integer():
            return sorted_data[int(index)]
        else:
            lower = sorted_data[int(index)]
            upper = sorted_data[int(index) + 1]
            return lower + (upper - lower) * (index - int(index))


# Global performance monitor instance
performance_monitor = PerformanceMonitor()