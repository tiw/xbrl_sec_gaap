"""
Load balancing mechanism for high concurrency access.
"""

import asyncio
import threading
import time
from typing import Dict, List, Optional, Callable, Any, Tuple
from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import Enum
import logging
from collections import deque
import random

logger = logging.getLogger(__name__)


class LoadBalancingStrategy(Enum):
    """Load balancing strategies."""
    ROUND_ROBIN = "round_robin"
    LEAST_CONNECTIONS = "least_connections"
    WEIGHTED_ROUND_ROBIN = "weighted_round_robin"
    RESPONSE_TIME = "response_time"


@dataclass
class WorkerNode:
    """Represents a worker node in the load balancer."""
    id: str
    weight: int = 1
    active_connections: int = 0
    total_requests: int = 0
    total_response_time_ms: float = 0.0
    last_request_time: Optional[datetime] = None
    is_healthy: bool = True
    max_connections: int = 100


@dataclass
class RequestMetrics:
    """Metrics for a processed request."""
    worker_id: str
    start_time: datetime
    end_time: datetime
    response_time_ms: float
    success: bool
    error: Optional[str] = None


class LoadBalancer:
    """
    Load balancer for distributing requests across multiple worker instances.
    Supports various load balancing strategies and connection pooling.
    """
    
    def __init__(self, strategy: LoadBalancingStrategy = LoadBalancingStrategy.LEAST_CONNECTIONS):
        self.strategy = strategy
        self.workers: Dict[str, WorkerNode] = {}
        self.request_queue: deque = deque()
        self.request_metrics: deque = deque(maxlen=10000)
        self._lock = threading.RLock()
        self._round_robin_index = 0
        
        # Configuration
        self.max_queue_size = 1000
        self.request_timeout_seconds = 30
        self.health_check_interval_seconds = 60
        self.circuit_breaker_threshold = 5  # failures before marking unhealthy
        
        # Circuit breaker state
        self.worker_failures: Dict[str, int] = {}
        self.worker_last_failure: Dict[str, datetime] = {}
        
        # Background tasks
        self._health_check_active = False
        self._health_check_thread: Optional[threading.Thread] = None
        
    def add_worker(self, worker_id: str, weight: int = 1, max_connections: int = 100):
        """Add a worker node to the load balancer."""
        with self._lock:
            self.workers[worker_id] = WorkerNode(
                id=worker_id,
                weight=weight,
                max_connections=max_connections
            )
            self.worker_failures[worker_id] = 0
            
        logger.info(f"Added worker node: {worker_id} (weight: {weight}, max_connections: {max_connections})")
        
    def remove_worker(self, worker_id: str):
        """Remove a worker node from the load balancer."""
        with self._lock:
            if worker_id in self.workers:
                del self.workers[worker_id]
                self.worker_failures.pop(worker_id, None)
                self.worker_last_failure.pop(worker_id, None)
                
        logger.info(f"Removed worker node: {worker_id}")
        
    def start_health_monitoring(self):
        """Start background health monitoring of worker nodes."""
        if self._health_check_active:
            return
            
        self._health_check_active = True
        self._health_check_thread = threading.Thread(
            target=self._monitor_worker_health,
            daemon=True
        )
        self._health_check_thread.start()
        logger.info("Load balancer health monitoring started")
        
    def stop_health_monitoring(self):
        """Stop background health monitoring."""
        self._health_check_active = False
        if self._health_check_thread:
            self._health_check_thread.join(timeout=5)
        logger.info("Load balancer health monitoring stopped")
        
    def _monitor_worker_health(self):
        """Background thread for monitoring worker health."""
        while self._health_check_active:
            try:
                self._check_worker_health()
                self._reset_recovered_workers()
            except Exception as e:
                logger.error(f"Error during worker health monitoring: {e}")
                
            time.sleep(self.health_check_interval_seconds)
            
    def _check_worker_health(self):
        """Check health of all worker nodes."""
        with self._lock:
            for worker_id, worker in self.workers.items():
                # Check if worker has too many failures
                failures = self.worker_failures.get(worker_id, 0)
                if failures >= self.circuit_breaker_threshold:
                    if worker.is_healthy:
                        worker.is_healthy = False
                        logger.warning(f"Worker {worker_id} marked as unhealthy due to failures")
                        
    def _reset_recovered_workers(self):
        """Reset workers that may have recovered."""
        now = datetime.now()
        recovery_window = timedelta(minutes=5)  # Allow recovery after 5 minutes
        
        with self._lock:
            for worker_id, worker in self.workers.items():
                if not worker.is_healthy:
                    last_failure = self.worker_last_failure.get(worker_id)
                    if last_failure and (now - last_failure) > recovery_window:
                        # Reset failure count and mark as healthy for testing
                        self.worker_failures[worker_id] = 0
                        worker.is_healthy = True
                        logger.info(f"Worker {worker_id} marked as healthy for recovery testing")
                        
    def select_worker(self) -> Optional[str]:
        """Select the best worker based on the load balancing strategy."""
        with self._lock:
            healthy_workers = {
                worker_id: worker for worker_id, worker in self.workers.items()
                if worker.is_healthy and worker.active_connections < worker.max_connections
            }
            
            if not healthy_workers:
                logger.warning("No healthy workers available")
                return None
                
            if self.strategy == LoadBalancingStrategy.ROUND_ROBIN:
                return self._select_round_robin(healthy_workers)
            elif self.strategy == LoadBalancingStrategy.LEAST_CONNECTIONS:
                return self._select_least_connections(healthy_workers)
            elif self.strategy == LoadBalancingStrategy.WEIGHTED_ROUND_ROBIN:
                return self._select_weighted_round_robin(healthy_workers)
            elif self.strategy == LoadBalancingStrategy.RESPONSE_TIME:
                return self._select_by_response_time(healthy_workers)
            else:
                # Default to least connections
                return self._select_least_connections(healthy_workers)
                
    def _select_round_robin(self, workers: Dict[str, WorkerNode]) -> str:
        """Select worker using round-robin strategy."""
        worker_ids = list(workers.keys())
        selected_id = worker_ids[self._round_robin_index % len(worker_ids)]
        self._round_robin_index += 1
        return selected_id
        
    def _select_least_connections(self, workers: Dict[str, WorkerNode]) -> str:
        """Select worker with least active connections."""
        return min(workers.keys(), key=lambda w_id: workers[w_id].active_connections)
        
    def _select_weighted_round_robin(self, workers: Dict[str, WorkerNode]) -> str:
        """Select worker using weighted round-robin strategy."""
        # Create weighted list
        weighted_workers = []
        for worker_id, worker in workers.items():
            weighted_workers.extend([worker_id] * worker.weight)
            
        if not weighted_workers:
            return list(workers.keys())[0]
            
        selected_id = weighted_workers[self._round_robin_index % len(weighted_workers)]
        self._round_robin_index += 1
        return selected_id
        
    def _select_by_response_time(self, workers: Dict[str, WorkerNode]) -> str:
        """Select worker with best average response time."""
        def avg_response_time(worker: WorkerNode) -> float:
            if worker.total_requests == 0:
                return 0.0  # Prefer workers with no history
            return worker.total_response_time_ms / worker.total_requests
            
        return min(workers.keys(), key=lambda w_id: avg_response_time(workers[w_id]))
        
    async def execute_request(self, request_func: Callable, *args, **kwargs) -> Any:
        """Execute a request using load balancing."""
        worker_id = self.select_worker()
        if not worker_id:
            raise RuntimeError("No available workers")
            
        start_time = datetime.now()
        
        try:
            # Increment active connections
            with self._lock:
                self.workers[worker_id].active_connections += 1
                
            # Execute the request
            result = await self._execute_with_timeout(request_func, *args, **kwargs)
            
            # Record success
            end_time = datetime.now()
            response_time_ms = (end_time - start_time).total_seconds() * 1000
            
            self._record_request_success(worker_id, start_time, end_time, response_time_ms)
            
            return result
            
        except Exception as e:
            # Record failure
            end_time = datetime.now()
            response_time_ms = (end_time - start_time).total_seconds() * 1000
            
            self._record_request_failure(worker_id, start_time, end_time, response_time_ms, str(e))
            raise
            
        finally:
            # Decrement active connections
            with self._lock:
                if worker_id in self.workers:
                    self.workers[worker_id].active_connections = max(0, 
                        self.workers[worker_id].active_connections - 1)
                    
    async def _execute_with_timeout(self, request_func: Callable, *args, **kwargs) -> Any:
        """Execute request with timeout."""
        try:
            if asyncio.iscoroutinefunction(request_func):
                return await asyncio.wait_for(
                    request_func(*args, **kwargs),
                    timeout=self.request_timeout_seconds
                )
            else:
                # Run synchronous function in thread pool
                loop = asyncio.get_event_loop()
                return await asyncio.wait_for(
                    loop.run_in_executor(None, lambda: request_func(*args, **kwargs)),
                    timeout=self.request_timeout_seconds
                )
        except asyncio.TimeoutError:
            raise TimeoutError(f"Request timed out after {self.request_timeout_seconds} seconds")
            
    def _record_request_success(self, worker_id: str, start_time: datetime, 
                              end_time: datetime, response_time_ms: float):
        """Record successful request metrics."""
        with self._lock:
            if worker_id in self.workers:
                worker = self.workers[worker_id]
                worker.total_requests += 1
                worker.total_response_time_ms += response_time_ms
                worker.last_request_time = end_time
                
                # Reset failure count on success
                self.worker_failures[worker_id] = 0
                
            metrics = RequestMetrics(
                worker_id=worker_id,
                start_time=start_time,
                end_time=end_time,
                response_time_ms=response_time_ms,
                success=True
            )
            self.request_metrics.append(metrics)
            
    def _record_request_failure(self, worker_id: str, start_time: datetime,
                              end_time: datetime, response_time_ms: float, error: str):
        """Record failed request metrics."""
        with self._lock:
            if worker_id in self.workers:
                worker = self.workers[worker_id]
                worker.total_requests += 1
                worker.last_request_time = end_time
                
                # Increment failure count
                self.worker_failures[worker_id] = self.worker_failures.get(worker_id, 0) + 1
                self.worker_last_failure[worker_id] = end_time
                
            metrics = RequestMetrics(
                worker_id=worker_id,
                start_time=start_time,
                end_time=end_time,
                response_time_ms=response_time_ms,
                success=False,
                error=error
            )
            self.request_metrics.append(metrics)
            
    def get_worker_stats(self) -> Dict[str, Dict[str, Any]]:
        """Get statistics for all workers."""
        with self._lock:
            stats = {}
            for worker_id, worker in self.workers.items():
                avg_response_time = (
                    worker.total_response_time_ms / worker.total_requests
                    if worker.total_requests > 0 else 0.0
                )
                
                stats[worker_id] = {
                    'is_healthy': worker.is_healthy,
                    'active_connections': worker.active_connections,
                    'max_connections': worker.max_connections,
                    'total_requests': worker.total_requests,
                    'avg_response_time_ms': avg_response_time,
                    'weight': worker.weight,
                    'failure_count': self.worker_failures.get(worker_id, 0),
                    'last_request_time': worker.last_request_time.isoformat() if worker.last_request_time else None
                }
                
            return stats
            
    def get_load_balancer_stats(self) -> Dict[str, Any]:
        """Get overall load balancer statistics."""
        with self._lock:
            total_workers = len(self.workers)
            healthy_workers = sum(1 for w in self.workers.values() if w.is_healthy)
            total_active_connections = sum(w.active_connections for w in self.workers.values())
            
            # Calculate recent success rate
            recent_requests = [m for m in self.request_metrics 
                             if (datetime.now() - m.start_time).total_seconds() < 300]  # Last 5 minutes
            success_rate = (
                sum(1 for r in recent_requests if r.success) / len(recent_requests)
                if recent_requests else 1.0
            )
            
            return {
                'strategy': self.strategy.value,
                'total_workers': total_workers,
                'healthy_workers': healthy_workers,
                'total_active_connections': total_active_connections,
                'queue_size': len(self.request_queue),
                'max_queue_size': self.max_queue_size,
                'recent_success_rate': success_rate,
                'total_requests_processed': len(self.request_metrics)
            }


# Global load balancer instance
load_balancer = LoadBalancer()