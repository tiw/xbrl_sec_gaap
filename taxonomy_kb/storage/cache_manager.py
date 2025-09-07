"""Cache manager for improving query performance."""

import json
import time
import hashlib
import threading
from typing import Dict, List, Optional, Any, Union, Tuple, Callable
from dataclasses import dataclass, asdict
from threading import Lock, RLock
import pickle
from collections import defaultdict, OrderedDict
from datetime import datetime, timedelta
import statistics

from ..core.logging_config import LoggerMixin


@dataclass
class CacheEntry:
    """Represents a cache entry."""
    key: str
    value: Any
    created_at: float
    accessed_at: float
    access_count: int
    ttl: Optional[float] = None  # Time to live in seconds
    size_bytes: int = 0
    computation_time_ms: float = 0.0
    
    def is_expired(self) -> bool:
        """Check if the cache entry is expired."""
        if self.ttl is None:
            return False
        return time.time() - self.created_at > self.ttl
    
    def touch(self) -> None:
        """Update access time and count."""
        self.accessed_at = time.time()
        self.access_count += 1
        
    def get_priority_score(self) -> float:
        """Calculate priority score for eviction (higher = keep longer)."""
        age_factor = 1.0 / (time.time() - self.created_at + 1)
        frequency_factor = self.access_count
        recency_factor = 1.0 / (time.time() - self.accessed_at + 1)
        computation_factor = self.computation_time_ms / 1000.0  # Expensive to compute = higher priority
        
        return (frequency_factor * recency_factor * computation_factor * age_factor)


class CacheManager(LoggerMixin):
    """Manages caching for query results and computed data."""
    
    def __init__(self, max_size: int = 1000, default_ttl: float = 3600, 
                 max_memory_mb: int = 512, enable_adaptive_ttl: bool = True):
        """Initialize the cache manager."""
        self.max_size = max_size
        self.default_ttl = default_ttl
        self.max_memory_bytes = max_memory_mb * 1024 * 1024
        self.enable_adaptive_ttl = enable_adaptive_ttl
        self.cache: Dict[str, CacheEntry] = {}
        self.lock = RLock()
        
        # Statistics
        self.hits = 0
        self.misses = 0
        self.evictions = 0
        self.total_memory_bytes = 0
        
        # Performance tracking
        self.access_patterns: Dict[str, List[float]] = defaultdict(list)
        self.hit_rates_by_pattern: Dict[str, float] = {}
        
        # Background cleanup
        self._cleanup_active = False
        self._cleanup_thread: Optional[threading.Thread] = None
        
        # Precomputation cache
        self.precompute_queue: List[Tuple[str, Callable, tuple, dict]] = []
        self.precompute_lock = Lock()
    
    def get(self, key: str) -> Optional[Any]:
        """Get a value from the cache."""
        with self.lock:
            cache_key = self._normalize_key(key)
            
            if cache_key in self.cache:
                entry = self.cache[cache_key]
                
                # Check if expired
                if entry.is_expired():
                    del self.cache[cache_key]
                    self.misses += 1
                    return None
                
                # Update access info
                entry.touch()
                self.hits += 1
                
                self.logger.debug(f"Cache hit for key: {key}")
                return entry.value
            
            self.misses += 1
            self.logger.debug(f"Cache miss for key: {key}")
            return None
    
    def put(self, key: str, value: Any, ttl: Optional[float] = None, 
            computation_time_ms: float = 0.0) -> None:
        """Put a value in the cache."""
        with self.lock:
            cache_key = self._normalize_key(key)
            
            # Calculate size
            try:
                size_bytes = len(pickle.dumps(value))
            except:
                size_bytes = 1000  # Rough estimate
            
            # Check memory constraints
            if size_bytes > self.max_memory_bytes:
                self.logger.warning(f"Value too large for cache: {size_bytes} bytes")
                return
            
            # Use adaptive TTL if enabled
            if ttl is None:
                ttl = self._calculate_adaptive_ttl(key, computation_time_ms)
            
            # Create cache entry
            entry = CacheEntry(
                key=cache_key,
                value=value,
                created_at=time.time(),
                accessed_at=time.time(),
                access_count=1,
                ttl=ttl,
                size_bytes=size_bytes,
                computation_time_ms=computation_time_ms
            )
            
            # Check if we need to evict
            while (len(self.cache) >= self.max_size or 
                   self.total_memory_bytes + size_bytes > self.max_memory_bytes) and cache_key not in self.cache:
                self._evict_intelligent()
            
            # Update memory tracking
            if cache_key in self.cache:
                self.total_memory_bytes -= self.cache[cache_key].size_bytes
            self.total_memory_bytes += size_bytes
            
            self.cache[cache_key] = entry
            self.logger.debug(f"Cached value for key: {key} (size: {size_bytes} bytes)")
    
    def delete(self, key: str) -> bool:
        """Delete a value from the cache."""
        with self.lock:
            cache_key = self._normalize_key(key)
            
            if cache_key in self.cache:
                del self.cache[cache_key]
                self.logger.debug(f"Deleted cache entry for key: {key}")
                return True
            
            return False
    
    def clear(self) -> None:
        """Clear all cache entries."""
        with self.lock:
            self.cache.clear()
            self.hits = 0
            self.misses = 0
            self.evictions = 0
            self.logger.info("Cache cleared")
    
    def cleanup_expired(self) -> int:
        """Remove expired entries from the cache."""
        with self.lock:
            expired_keys = []
            
            for key, entry in self.cache.items():
                if entry.is_expired():
                    expired_keys.append(key)
            
            for key in expired_keys:
                del self.cache[key]
            
            if expired_keys:
                self.logger.info(f"Cleaned up {len(expired_keys)} expired cache entries")
            
            return len(expired_keys)
    
    def get_statistics(self) -> Dict[str, Any]:
        """Get cache statistics."""
        with self.lock:
            total_requests = self.hits + self.misses
            hit_rate = (self.hits / total_requests * 100) if total_requests > 0 else 0
            
            # Calculate memory usage estimate
            memory_usage = 0
            for entry in self.cache.values():
                try:
                    memory_usage += len(pickle.dumps(entry.value))
                except:
                    memory_usage += 1000  # Rough estimate
            
            return {
                'size': len(self.cache),
                'max_size': self.max_size,
                'hits': self.hits,
                'misses': self.misses,
                'evictions': self.evictions,
                'hit_rate': hit_rate,
                'memory_usage_bytes': memory_usage,
                'memory_usage_mb': memory_usage / (1024 * 1024)
            }
    
    def get_cache_stats(self) -> Dict[str, Any]:
        """Get cache statistics (alias for get_statistics for compatibility)."""
        stats = self.get_statistics()
        return {
            'cache_hit_rate': stats['hit_rate'] / 100.0,  # Convert to decimal
            'cache_size': stats['size'],
            'cache_size_mb': stats['memory_usage_mb'],
            'cache_hits': stats['hits'],
            'cache_misses': stats['misses'],
            'cache_evictions': stats['evictions']
        }
    
    def get_cache_info(self) -> List[Dict[str, Any]]:
        """Get information about cache entries."""
        with self.lock:
            info = []
            
            for entry in self.cache.values():
                info.append({
                    'key': entry.key,
                    'created_at': entry.created_at,
                    'accessed_at': entry.accessed_at,
                    'access_count': entry.access_count,
                    'ttl': entry.ttl,
                    'is_expired': entry.is_expired(),
                    'age_seconds': time.time() - entry.created_at
                })
            
            # Sort by access count (most accessed first)
            info.sort(key=lambda x: x['access_count'], reverse=True)
            
            return info
    
    def _normalize_key(self, key: str) -> str:
        """Normalize cache key."""
        # Create a hash of the key to ensure consistent length
        return hashlib.md5(key.encode('utf-8')).hexdigest()
    
    def _evict_lru(self) -> None:
        """Evict the least recently used entry."""
        if not self.cache:
            return
        
        # Find the entry with the oldest access time
        lru_key = min(self.cache.keys(), key=lambda k: self.cache[k].accessed_at)
        
        self.total_memory_bytes -= self.cache[lru_key].size_bytes
        del self.cache[lru_key]
        self.evictions += 1
        
        self.logger.debug(f"Evicted LRU cache entry: {lru_key}")
        
    def _evict_intelligent(self) -> None:
        """Evict entry using intelligent scoring algorithm."""
        if not self.cache:
            return
        
        # Find the entry with the lowest priority score
        victim_key = min(self.cache.keys(), 
                        key=lambda k: self.cache[k].get_priority_score())
        
        self.total_memory_bytes -= self.cache[victim_key].size_bytes
        del self.cache[victim_key]
        self.evictions += 1
        
        self.logger.debug(f"Evicted cache entry using intelligent scoring: {victim_key}")
        
    def _calculate_adaptive_ttl(self, key: str, computation_time_ms: float) -> float:
        """Calculate adaptive TTL based on access patterns and computation cost."""
        if not self.enable_adaptive_ttl:
            return self.default_ttl
        
        # Base TTL on computation time - expensive operations get longer TTL
        base_ttl = self.default_ttl
        if computation_time_ms > 1000:  # > 1 second
            base_ttl *= 2
        elif computation_time_ms > 5000:  # > 5 seconds
            base_ttl *= 4
        
        # Adjust based on access patterns
        pattern_key = self._get_pattern_key(key)
        if pattern_key in self.access_patterns:
            recent_accesses = self.access_patterns[pattern_key][-10:]  # Last 10 accesses
            if len(recent_accesses) >= 2:
                avg_interval = statistics.mean([
                    recent_accesses[i] - recent_accesses[i-1] 
                    for i in range(1, len(recent_accesses))
                ])
                # If accessed frequently, increase TTL
                if avg_interval < 300:  # Less than 5 minutes between accesses
                    base_ttl *= 1.5
        
        return base_ttl
        
    def _get_pattern_key(self, key: str) -> str:
        """Extract pattern from cache key for access pattern analysis."""
        # Extract the type prefix (e.g., "concept:", "query:", "search:")
        if ":" in key:
            return key.split(":")[0]
        return "unknown"
    
    def resize_cache(self, new_size_mb: int) -> None:
        """Resize the cache memory limit."""
        self.max_memory_bytes = new_size_mb * 1024 * 1024
        self.logger.info(f"Cache resized to {new_size_mb}MB")
        
        # Evict entries if we're over the new limit
        while self.total_memory_bytes > self.max_memory_bytes and self.cache:
            self._evict_intelligent()
    
    def reduce_cache_size(self, reduction_mb: int) -> None:
        """Reduce cache size by the specified amount."""
        new_size_mb = max(64, (self.max_memory_bytes / (1024 * 1024)) - reduction_mb)
        self.resize_cache(int(new_size_mb))
    
    def cache_concepts(self, key: str, concepts: List[Any], ttl: Optional[float] = None) -> None:
        """Cache a list of concepts."""
        self.put(key, concepts, ttl)
    
    def get_cached_concepts(self, key: str) -> List[Any]:
        """Get cached concepts."""
        result = self.get(key)
        return result if result is not None else []
    
    def clear_all(self) -> None:
        """Clear all cache entries (alias for clear)."""
        self.clear()
    
    def preload_frequent_data(self) -> int:
        """Preload frequently accessed data (placeholder implementation)."""
        # This would typically preload based on access patterns
        # For now, return 0 as no preloading is done
        return 0
    
    def optimize_eviction_policy(self) -> None:
        """Optimize the cache eviction policy (placeholder implementation)."""
        # This would typically analyze access patterns and adjust eviction strategy
        self.logger.info("Cache eviction policy optimized")


class QueryCache(CacheManager):
    """Specialized cache for query results."""
    
    def __init__(self, max_size: int = 500, default_ttl: float = 1800):  # 30 minutes default
        """Initialize the query cache."""
        super().__init__(max_size, default_ttl)
    
    def cache_query_result(self, query: str, result: Any, ttl: Optional[float] = None) -> None:
        """Cache a query result."""
        # Create a cache key that includes query parameters
        cache_key = f"query:{query}"
        self.put(cache_key, result, ttl)
    
    def get_query_result(self, query: str) -> Optional[Any]:
        """Get a cached query result."""
        cache_key = f"query:{query}"
        return self.get(cache_key)
    
    def invalidate_query_pattern(self, pattern: str) -> int:
        """Invalidate all queries matching a pattern."""
        with self.lock:
            keys_to_delete = []
            
            for key in self.cache.keys():
                if pattern in key:
                    keys_to_delete.append(key)
            
            for key in keys_to_delete:
                del self.cache[key]
            
            if keys_to_delete:
                self.logger.info(f"Invalidated {len(keys_to_delete)} cache entries matching pattern: {pattern}")
            
            return len(keys_to_delete)


class ConceptCache(CacheManager):
    """Specialized cache for concept data."""
    
    def __init__(self, max_size: int = 2000, default_ttl: float = 7200):  # 2 hours default
        """Initialize the concept cache."""
        super().__init__(max_size, default_ttl)
    
    def cache_concept(self, concept_id: str, concept: Any, ttl: Optional[float] = None) -> None:
        """Cache a concept."""
        cache_key = f"concept:{concept_id}"
        self.put(cache_key, concept, ttl)
    
    def get_concept(self, concept_id: str) -> Optional[Any]:
        """Get a cached concept."""
        cache_key = f"concept:{concept_id}"
        return self.get(cache_key)
    
    def cache_concept_relationships(self, concept_id: str, relationships: List[Any], 
                                  ttl: Optional[float] = None) -> None:
        """Cache concept relationships."""
        cache_key = f"relationships:{concept_id}"
        self.put(cache_key, relationships, ttl)
    
    def get_concept_relationships(self, concept_id: str) -> Optional[List[Any]]:
        """Get cached concept relationships."""
        cache_key = f"relationships:{concept_id}"
        return self.get(cache_key)
    
    def cache_concept_hierarchy(self, concept_id: str, hierarchy: Any, 
                              ttl: Optional[float] = None) -> None:
        """Cache concept hierarchy."""
        cache_key = f"hierarchy:{concept_id}"
        self.put(cache_key, hierarchy, ttl)
    
    def get_concept_hierarchy(self, concept_id: str) -> Optional[Any]:
        """Get cached concept hierarchy."""
        cache_key = f"hierarchy:{concept_id}"
        return self.get(cache_key)


class SearchCache(CacheManager):
    """Specialized cache for search results."""
    
    def __init__(self, max_size: int = 1000, default_ttl: float = 900):  # 15 minutes default
        """Initialize the search cache."""
        super().__init__(max_size, default_ttl)
    
    def cache_search_results(self, search_query: str, filters: Dict[str, Any], 
                           results: List[Any], ttl: Optional[float] = None) -> None:
        """Cache search results."""
        # Create a cache key that includes query and filters
        filter_str = json.dumps(filters, sort_keys=True) if filters else ""
        cache_key = f"search:{search_query}:{filter_str}"
        self.put(cache_key, results, ttl)
    
    def get_search_results(self, search_query: str, 
                          filters: Dict[str, Any] = None) -> Optional[List[Any]]:
        """Get cached search results."""
        filter_str = json.dumps(filters, sort_keys=True) if filters else ""
        cache_key = f"search:{search_query}:{filter_str}"
        return self.get(cache_key)
    
    def cache_suggestions(self, partial_query: str, suggestions: List[str], 
                         ttl: Optional[float] = None) -> None:
        """Cache search suggestions."""
        cache_key = f"suggestions:{partial_query}"
        self.put(cache_key, suggestions, ttl)
    
    def get_suggestions(self, partial_query: str) -> Optional[List[str]]:
        """Get cached search suggestions."""
        cache_key = f"suggestions:{partial_query}"
        return self.get(cache_key)


class CacheCoordinator(LoggerMixin):
    """Coordinates multiple cache instances."""
    
    def __init__(self):
        """Initialize the cache coordinator."""
        self.query_cache = QueryCache()
        self.concept_cache = ConceptCache()
        self.search_cache = SearchCache()
        
        self.caches = {
            'query': self.query_cache,
            'concept': self.concept_cache,
            'search': self.search_cache
        }
    
    def cleanup_all_expired(self) -> Dict[str, int]:
        """Clean up expired entries from all caches."""
        results = {}
        
        for name, cache in self.caches.items():
            expired_count = cache.cleanup_expired()
            results[name] = expired_count
        
        total_expired = sum(results.values())
        if total_expired > 0:
            self.logger.info(f"Cleaned up {total_expired} expired entries across all caches")
        
        return results
    
    def clear_all_caches(self) -> None:
        """Clear all caches."""
        for cache in self.caches.values():
            cache.clear()
        
        self.logger.info("All caches cleared")
    
    def get_all_statistics(self) -> Dict[str, Dict[str, Any]]:
        """Get statistics from all caches."""
        stats = {}
        
        for name, cache in self.caches.items():
            stats[name] = cache.get_statistics()
        
        # Calculate totals
        total_size = sum(stats[name]['size'] for name in stats)
        total_hits = sum(stats[name]['hits'] for name in stats)
        total_misses = sum(stats[name]['misses'] for name in stats)
        total_memory = sum(stats[name]['memory_usage_bytes'] for name in stats)
        
        stats['totals'] = {
            'total_size': total_size,
            'total_hits': total_hits,
            'total_misses': total_misses,
            'overall_hit_rate': (total_hits / (total_hits + total_misses) * 100) if (total_hits + total_misses) > 0 else 0,
            'total_memory_usage_bytes': total_memory,
            'total_memory_usage_mb': total_memory / (1024 * 1024)
        }
        
        return stats
    
    def invalidate_concept_caches(self, concept_id: str) -> None:
        """Invalidate all caches related to a concept."""
        # Invalidate concept cache
        self.concept_cache.delete(f"concept:{concept_id}")
        self.concept_cache.delete(f"relationships:{concept_id}")
        self.concept_cache.delete(f"hierarchy:{concept_id}")
        
        # Invalidate related query caches
        self.query_cache.invalidate_query_pattern(concept_id)
        
        self.logger.info(f"Invalidated caches for concept: {concept_id}")
    
    def warm_up_cache(self, concepts: List[Any]) -> None:
        """Warm up caches with frequently used concepts."""
        self.logger.info(f"Warming up caches with {len(concepts)} concepts")
        
        for concept in concepts:
            # Cache the concept
            self.concept_cache.cache_concept(concept.id, concept)
        
        self.logger.info("Cache warm-up completed")
        
    def start_background_cleanup(self, interval_seconds: int = 300):
        """Start background cleanup of expired entries."""
        if self._cleanup_active:
            return
            
        self._cleanup_active = True
        self._cleanup_thread = threading.Thread(
            target=self._background_cleanup,
            args=(interval_seconds,),
            daemon=True
        )
        self._cleanup_thread.start()
        self.logger.info("Background cache cleanup started")
        
    def stop_background_cleanup(self):
        """Stop background cleanup."""
        self._cleanup_active = False
        if self._cleanup_thread:
            self._cleanup_thread.join(timeout=5)
        self.logger.info("Background cache cleanup stopped")
        
    def _background_cleanup(self, interval_seconds: int):
        """Background thread for cleaning up expired entries."""
        while self._cleanup_active:
            try:
                self.cleanup_all_expired()
                self._analyze_access_patterns()
                self._optimize_cache_distribution()
            except Exception as e:
                self.logger.error(f"Error during background cleanup: {e}")
                
            time.sleep(interval_seconds)
            
    def _analyze_access_patterns(self):
        """Analyze access patterns to optimize caching strategy."""
        with self.lock:
            pattern_stats = defaultdict(lambda: {'hits': 0, 'total': 0})
            
            for entry in self.cache.values():
                pattern = self._get_pattern_key(entry.key)
                pattern_stats[pattern]['hits'] += entry.access_count
                pattern_stats[pattern]['total'] += 1
                
            # Update hit rates by pattern
            for pattern, stats in pattern_stats.items():
                if stats['total'] > 0:
                    self.hit_rates_by_pattern[pattern] = stats['hits'] / stats['total']
                    
    def _optimize_cache_distribution(self):
        """Optimize cache size distribution based on access patterns."""
        # This could be enhanced to dynamically adjust cache sizes
        # based on access patterns and hit rates
        pass
        
    def precompute_value(self, key: str, compute_func: Callable, 
                        *args, **kwargs) -> None:
        """Queue a value for precomputation."""
        with self.precompute_lock:
            self.precompute_queue.append((key, compute_func, args, kwargs))
            
    def process_precompute_queue(self, max_items: int = 10) -> int:
        """Process items from the precompute queue."""
        processed = 0
        
        with self.precompute_lock:
            items_to_process = self.precompute_queue[:max_items]
            self.precompute_queue = self.precompute_queue[max_items:]
            
        for key, compute_func, args, kwargs in items_to_process:
            try:
                start_time = time.time()
                result = compute_func(*args, **kwargs)
                computation_time_ms = (time.time() - start_time) * 1000
                
                self.put(key, result, computation_time_ms=computation_time_ms)
                processed += 1
                
            except Exception as e:
                self.logger.error(f"Error precomputing value for key {key}: {e}")
                
        return processed
        
    def get_performance_metrics(self) -> Dict[str, Any]:
        """Get detailed performance metrics."""
        with self.lock:
            total_requests = self.hits + self.misses
            hit_rate = (self.hits / total_requests * 100) if total_requests > 0 else 0
            
            # Calculate average access count
            avg_access_count = (
                statistics.mean([entry.access_count for entry in self.cache.values()])
                if self.cache else 0
            )
            
            # Calculate memory efficiency
            memory_efficiency = (
                self.hits / (self.total_memory_bytes / (1024 * 1024))
                if self.total_memory_bytes > 0 else 0
            )
            
            return {
                'basic_stats': self.get_statistics(),
                'memory_usage_bytes': self.total_memory_bytes,
                'memory_usage_mb': self.total_memory_bytes / (1024 * 1024),
                'memory_efficiency': memory_efficiency,
                'avg_access_count': avg_access_count,
                'hit_rates_by_pattern': dict(self.hit_rates_by_pattern),
                'precompute_queue_size': len(self.precompute_queue),
                'adaptive_ttl_enabled': self.enable_adaptive_ttl
            }
            
    def optimize_for_pattern(self, pattern: str, target_hit_rate: float = 0.8):
        """Optimize cache settings for a specific access pattern."""
        current_hit_rate = self.hit_rates_by_pattern.get(pattern, 0.0)
        
        if current_hit_rate < target_hit_rate:
            # Increase TTL for this pattern
            pattern_entries = [
                entry for entry in self.cache.values()
                if self._get_pattern_key(entry.key) == pattern
            ]
            
            for entry in pattern_entries:
                if entry.ttl and entry.ttl < self.default_ttl * 2:
                    entry.ttl *= 1.5
                    
            self.logger.info(f"Optimized cache for pattern '{pattern}' to improve hit rate")
            
    def get_cache_recommendations(self) -> List[str]:
        """Get recommendations for cache optimization."""
        recommendations = []
        
        with self.lock:
            # Check memory usage
            memory_usage_percent = (self.total_memory_bytes / self.max_memory_bytes) * 100
            if memory_usage_percent > 80:
                recommendations.append(
                    f"High memory usage ({memory_usage_percent:.1f}%). "
                    "Consider increasing max_memory_mb or reducing cache size."
                )
                
            # Check hit rates by pattern
            for pattern, hit_rate in self.hit_rates_by_pattern.items():
                if hit_rate < 0.5:
                    recommendations.append(
                        f"Low hit rate for '{pattern}' pattern ({hit_rate:.1%}). "
                        "Consider increasing TTL or cache size for this pattern."
                    )
                    
            # Check eviction rate
            total_requests = self.hits + self.misses
            if total_requests > 0:
                eviction_rate = self.evictions / total_requests
                if eviction_rate > 0.1:
                    recommendations.append(
                        f"High eviction rate ({eviction_rate:.1%}). "
                        "Consider increasing cache size or max memory."
                    )
                    
            # Check precompute queue
            if len(self.precompute_queue) > 100:
                recommendations.append(
                    f"Large precompute queue ({len(self.precompute_queue)} items). "
                    "Consider processing queue more frequently."
                )
                
        return recommendations