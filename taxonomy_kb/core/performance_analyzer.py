"""
Performance analysis tools for identifying bottlenecks and optimization opportunities.
"""

import time
import statistics
from typing import Dict, List, Optional, Any, Tuple, Callable
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from collections import defaultdict, deque
import threading
import logging
from contextlib import contextmanager
import psutil
import json

logger = logging.getLogger(__name__)


@dataclass
class PerformanceProfile:
    """Performance profile for a specific operation or component."""
    name: str
    total_calls: int = 0
    total_time_ms: float = 0.0
    min_time_ms: float = float('inf')
    max_time_ms: float = 0.0
    avg_time_ms: float = 0.0
    p95_time_ms: float = 0.0
    p99_time_ms: float = 0.0
    error_count: int = 0
    last_called: Optional[datetime] = None
    call_times: deque = field(default_factory=lambda: deque(maxlen=1000))
    
    def add_measurement(self, duration_ms: float, error: bool = False):
        """Add a performance measurement."""
        self.total_calls += 1
        self.total_time_ms += duration_ms
        self.min_time_ms = min(self.min_time_ms, duration_ms)
        self.max_time_ms = max(self.max_time_ms, duration_ms)
        self.last_called = datetime.now()
        self.call_times.append(duration_ms)
        
        if error:
            self.error_count += 1
            
        # Update statistics
        self._update_statistics()
        
    def _update_statistics(self):
        """Update calculated statistics."""
        if self.total_calls > 0:
            self.avg_time_ms = self.total_time_ms / self.total_calls
            
        if len(self.call_times) > 0:
            sorted_times = sorted(self.call_times)
            self.p95_time_ms = self._percentile(sorted_times, 95)
            self.p99_time_ms = self._percentile(sorted_times, 99)
            
    @staticmethod
    def _percentile(data: List[float], percentile: int) -> float:
        """Calculate percentile value."""
        if not data:
            return 0.0
        index = (percentile / 100) * (len(data) - 1)
        if index.is_integer():
            return data[int(index)]
        else:
            lower = data[int(index)]
            upper = data[int(index) + 1]
            return lower + (upper - lower) * (index - int(index))


@dataclass
class BottleneckAnalysis:
    """Analysis of performance bottlenecks."""
    component: str
    severity: str  # 'low', 'medium', 'high', 'critical'
    description: str
    impact_score: float
    recommendations: List[str]
    metrics: Dict[str, Any]


class PerformanceAnalyzer:
    """
    Analyzes system performance to identify bottlenecks and optimization opportunities.
    """
    
    def __init__(self, max_profiles: int = 1000):
        self.max_profiles = max_profiles
        self.profiles: Dict[str, PerformanceProfile] = {}
        self.system_metrics: deque = deque(maxlen=1000)
        self._lock = threading.RLock()
        
        # Thresholds for bottleneck detection
        self.slow_operation_threshold_ms = 1000
        self.high_error_rate_threshold = 0.05  # 5%
        self.high_cpu_threshold = 80.0
        self.high_memory_threshold_mb = 1024
        
        # Analysis history
        self.bottleneck_history: List[BottleneckAnalysis] = []
        
    @contextmanager
    def profile_operation(self, operation_name: str):
        """Context manager for profiling operations."""
        start_time = time.time()
        error_occurred = False
        
        try:
            yield
        except Exception as e:
            error_occurred = True
            raise
        finally:
            end_time = time.time()
            duration_ms = (end_time - start_time) * 1000
            
            with self._lock:
                if operation_name not in self.profiles:
                    self.profiles[operation_name] = PerformanceProfile(name=operation_name)
                    
                self.profiles[operation_name].add_measurement(duration_ms, error_occurred)
                
    def add_system_metrics(self, cpu_percent: float, memory_mb: float, 
                          active_connections: int, query_queue_size: int):
        """Add system-level performance metrics."""
        metrics = {
            'timestamp': datetime.now(),
            'cpu_percent': cpu_percent,
            'memory_mb': memory_mb,
            'active_connections': active_connections,
            'query_queue_size': query_queue_size
        }
        
        with self._lock:
            self.system_metrics.append(metrics)
            
    def analyze_bottlenecks(self, time_window_minutes: int = 60) -> List[BottleneckAnalysis]:
        """Analyze performance data to identify bottlenecks."""
        bottlenecks = []
        cutoff_time = datetime.now() - timedelta(minutes=time_window_minutes)
        
        with self._lock:
            # Analyze operation performance
            for profile in self.profiles.values():
                if profile.last_called and profile.last_called >= cutoff_time:
                    bottleneck = self._analyze_operation_bottleneck(profile)
                    if bottleneck:
                        bottlenecks.append(bottleneck)
                        
            # Analyze system metrics
            recent_metrics = [
                m for m in self.system_metrics 
                if m['timestamp'] >= cutoff_time
            ]
            
            if recent_metrics:
                system_bottleneck = self._analyze_system_bottleneck(recent_metrics)
                if system_bottleneck:
                    bottlenecks.append(system_bottleneck)
                    
        # Sort by impact score (highest first)
        bottlenecks.sort(key=lambda x: x.impact_score, reverse=True)
        
        # Store in history
        self.bottleneck_history.extend(bottlenecks)
        if len(self.bottleneck_history) > 100:
            self.bottleneck_history = self.bottleneck_history[-100:]
            
        return bottlenecks
        
    def _analyze_operation_bottleneck(self, profile: PerformanceProfile) -> Optional[BottleneckAnalysis]:
        """Analyze a single operation profile for bottlenecks."""
        issues = []
        recommendations = []
        impact_score = 0.0
        
        # Check for slow operations
        if profile.avg_time_ms > self.slow_operation_threshold_ms:
            issues.append(f"Slow average response time: {profile.avg_time_ms:.1f}ms")
            recommendations.append("Consider optimizing the operation logic or adding caching")
            impact_score += profile.avg_time_ms / 100  # Higher time = higher impact
            
        # Check for high variability
        if len(profile.call_times) > 10:
            std_dev = statistics.stdev(profile.call_times)
            if std_dev > profile.avg_time_ms * 0.5:  # High variability
                issues.append(f"High response time variability: σ={std_dev:.1f}ms")
                recommendations.append("Investigate inconsistent performance causes")
                impact_score += std_dev / 100
                
        # Check for high error rate
        if profile.total_calls > 0:
            error_rate = profile.error_count / profile.total_calls
            if error_rate > self.high_error_rate_threshold:
                issues.append(f"High error rate: {error_rate:.1%}")
                recommendations.append("Investigate and fix error causes")
                impact_score += error_rate * 100
                
        # Check for performance degradation
        if len(profile.call_times) >= 20:
            recent_times = list(profile.call_times)[-10:]
            older_times = list(profile.call_times)[-20:-10]
            
            recent_avg = statistics.mean(recent_times)
            older_avg = statistics.mean(older_times)
            
            if recent_avg > older_avg * 1.5:  # 50% degradation
                issues.append(f"Performance degradation detected: {recent_avg/older_avg:.1f}x slower")
                recommendations.append("Investigate recent changes or resource constraints")
                impact_score += (recent_avg - older_avg) / 100
                
        if not issues:
            return None
            
        # Determine severity
        severity = 'low'
        if impact_score > 50:
            severity = 'critical'
        elif impact_score > 20:
            severity = 'high'
        elif impact_score > 10:
            severity = 'medium'
            
        return BottleneckAnalysis(
            component=f"Operation: {profile.name}",
            severity=severity,
            description="; ".join(issues),
            impact_score=impact_score,
            recommendations=recommendations,
            metrics={
                'avg_time_ms': profile.avg_time_ms,
                'p95_time_ms': profile.p95_time_ms,
                'p99_time_ms': profile.p99_time_ms,
                'error_rate': profile.error_count / profile.total_calls if profile.total_calls > 0 else 0,
                'total_calls': profile.total_calls
            }
        )
        
    def _analyze_system_bottleneck(self, metrics: List[Dict[str, Any]]) -> Optional[BottleneckAnalysis]:
        """Analyze system-level metrics for bottlenecks."""
        if not metrics:
            return None
            
        issues = []
        recommendations = []
        impact_score = 0.0
        
        # Calculate averages
        avg_cpu = statistics.mean([m['cpu_percent'] for m in metrics])
        avg_memory = statistics.mean([m['memory_mb'] for m in metrics])
        max_cpu = max([m['cpu_percent'] for m in metrics])
        max_memory = max([m['memory_mb'] for m in metrics])
        avg_connections = statistics.mean([m['active_connections'] for m in metrics])
        avg_queue_size = statistics.mean([m['query_queue_size'] for m in metrics])
        
        # Check CPU usage
        if avg_cpu > self.high_cpu_threshold:
            issues.append(f"High CPU usage: {avg_cpu:.1f}% average, {max_cpu:.1f}% peak")
            recommendations.append("Consider scaling horizontally or optimizing CPU-intensive operations")
            impact_score += avg_cpu
            
        # Check memory usage
        if avg_memory > self.high_memory_threshold_mb:
            issues.append(f"High memory usage: {avg_memory:.1f}MB average, {max_memory:.1f}MB peak")
            recommendations.append("Consider increasing memory limits or optimizing memory usage")
            impact_score += avg_memory / 100
            
        # Check queue buildup
        if avg_queue_size > 10:
            issues.append(f"Query queue buildup: {avg_queue_size:.1f} average size")
            recommendations.append("Consider increasing worker capacity or optimizing query processing")
            impact_score += avg_queue_size
            
        # Check connection saturation
        if avg_connections > 80:  # Assuming 100 is max
            issues.append(f"High connection count: {avg_connections:.1f} average")
            recommendations.append("Consider connection pooling or increasing connection limits")
            impact_score += avg_connections / 10
            
        if not issues:
            return None
            
        # Determine severity
        severity = 'low'
        if impact_score > 200:
            severity = 'critical'
        elif impact_score > 100:
            severity = 'high'
        elif impact_score > 50:
            severity = 'medium'
            
        return BottleneckAnalysis(
            component="System Resources",
            severity=severity,
            description="; ".join(issues),
            impact_score=impact_score,
            recommendations=recommendations,
            metrics={
                'avg_cpu_percent': avg_cpu,
                'max_cpu_percent': max_cpu,
                'avg_memory_mb': avg_memory,
                'max_memory_mb': max_memory,
                'avg_connections': avg_connections,
                'avg_queue_size': avg_queue_size
            }
        )
        
    def get_performance_summary(self, time_window_minutes: int = 60) -> Dict[str, Any]:
        """Get a comprehensive performance summary."""
        cutoff_time = datetime.now() - timedelta(minutes=time_window_minutes)
        
        with self._lock:
            # Get active profiles
            active_profiles = {
                name: profile for name, profile in self.profiles.items()
                if profile.last_called and profile.last_called >= cutoff_time
            }
            
            # Calculate summary statistics
            total_operations = sum(p.total_calls for p in active_profiles.values())
            total_errors = sum(p.error_count for p in active_profiles.values())
            
            # Find slowest operations
            slowest_ops = sorted(
                active_profiles.values(),
                key=lambda p: p.avg_time_ms,
                reverse=True
            )[:5]
            
            # Find most error-prone operations
            error_prone_ops = sorted(
                [p for p in active_profiles.values() if p.error_count > 0],
                key=lambda p: p.error_count / p.total_calls if p.total_calls > 0 else 0,
                reverse=True
            )[:5]
            
            # Recent system metrics
            recent_metrics = [
                m for m in self.system_metrics 
                if m['timestamp'] >= cutoff_time
            ]
            
            system_summary = {}
            if recent_metrics:
                system_summary = {
                    'avg_cpu_percent': statistics.mean([m['cpu_percent'] for m in recent_metrics]),
                    'avg_memory_mb': statistics.mean([m['memory_mb'] for m in recent_metrics]),
                    'avg_connections': statistics.mean([m['active_connections'] for m in recent_metrics]),
                    'avg_queue_size': statistics.mean([m['query_queue_size'] for m in recent_metrics])
                }
                
            return {
                'time_window_minutes': time_window_minutes,
                'total_operations': total_operations,
                'total_errors': total_errors,
                'overall_error_rate': total_errors / total_operations if total_operations > 0 else 0,
                'active_operation_count': len(active_profiles),
                'slowest_operations': [
                    {
                        'name': op.name,
                        'avg_time_ms': op.avg_time_ms,
                        'p95_time_ms': op.p95_time_ms,
                        'total_calls': op.total_calls
                    }
                    for op in slowest_ops
                ],
                'error_prone_operations': [
                    {
                        'name': op.name,
                        'error_rate': op.error_count / op.total_calls if op.total_calls > 0 else 0,
                        'error_count': op.error_count,
                        'total_calls': op.total_calls
                    }
                    for op in error_prone_ops
                ],
                'system_metrics': system_summary
            }
            
    def get_optimization_recommendations(self) -> List[str]:
        """Get optimization recommendations based on performance analysis."""
        recommendations = []
        
        # Analyze recent bottlenecks
        recent_bottlenecks = self.analyze_bottlenecks(time_window_minutes=60)
        
        # Group recommendations by category
        caching_recommendations = []
        scaling_recommendations = []
        optimization_recommendations = []
        
        for bottleneck in recent_bottlenecks:
            for rec in bottleneck.recommendations:
                if 'caching' in rec.lower():
                    caching_recommendations.append(rec)
                elif 'scaling' in rec.lower() or 'capacity' in rec.lower():
                    scaling_recommendations.append(rec)
                else:
                    optimization_recommendations.append(rec)
                    
        # Add category headers and deduplicate
        if caching_recommendations:
            recommendations.append("=== Caching Optimizations ===")
            recommendations.extend(list(set(caching_recommendations)))
            
        if scaling_recommendations:
            recommendations.append("=== Scaling Recommendations ===")
            recommendations.extend(list(set(scaling_recommendations)))
            
        if optimization_recommendations:
            recommendations.append("=== Performance Optimizations ===")
            recommendations.extend(list(set(optimization_recommendations)))
            
        # Add general recommendations based on patterns
        with self._lock:
            if len(self.profiles) > 50:
                recommendations.append("Consider consolidating similar operations to reduce overhead")
                
            high_variance_ops = [
                p for p in self.profiles.values()
                if len(p.call_times) > 10 and statistics.stdev(p.call_times) > p.avg_time_ms
            ]
            
            if len(high_variance_ops) > 5:
                recommendations.append("Multiple operations show high variance - investigate resource contention")
                
        return recommendations
        
    def export_performance_report(self, filepath: str, time_window_minutes: int = 60):
        """Export detailed performance report to file."""
        report = {
            'generated_at': datetime.now().isoformat(),
            'time_window_minutes': time_window_minutes,
            'summary': self.get_performance_summary(time_window_minutes),
            'bottlenecks': [
                {
                    'component': b.component,
                    'severity': b.severity,
                    'description': b.description,
                    'impact_score': b.impact_score,
                    'recommendations': b.recommendations,
                    'metrics': b.metrics
                }
                for b in self.analyze_bottlenecks(time_window_minutes)
            ],
            'optimization_recommendations': self.get_optimization_recommendations(),
            'operation_profiles': {
                name: {
                    'total_calls': profile.total_calls,
                    'avg_time_ms': profile.avg_time_ms,
                    'p95_time_ms': profile.p95_time_ms,
                    'p99_time_ms': profile.p99_time_ms,
                    'error_count': profile.error_count,
                    'error_rate': profile.error_count / profile.total_calls if profile.total_calls > 0 else 0
                }
                for name, profile in self.profiles.items()
            }
        }
        
        with open(filepath, 'w') as f:
            json.dump(report, f, indent=2, default=str)
            
        logger.info(f"Performance report exported to {filepath}")


# Global performance analyzer instance
performance_analyzer = PerformanceAnalyzer()