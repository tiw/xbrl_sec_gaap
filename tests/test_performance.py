"""
Performance tests for the taxonomy knowledge base system.
Tests system performance under various load conditions.
"""

import pytest
import asyncio
import time
import psutil
import os
import statistics
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import List, Dict, Any
from unittest.mock import Mock, patch

from taxonomy_kb.core.concept_extractor import ConceptExtractor
from taxonomy_kb.core.relationship_builder import RelationshipBuilder
from taxonomy_kb.core.semantic_indexer import SemanticIndexer
from taxonomy_kb.storage.knowledge_graph_db import KnowledgeGraphDB
from taxonomy_kb.core.query_engine import QueryEngine
from taxonomy_kb.core.search_engine import SearchEngine
from taxonomy_kb.models.base import Concept, Relationship, PeriodType, BalanceType


@pytest.mark.slow
class TestPerformanceBenchmarks:
    """Performance benchmark tests for core components."""

    def setup_method(self):
        """Set up performance test environment."""
        self.knowledge_graph_db = KnowledgeGraphDB(":memory:")
        self.query_engine = QueryEngine(self.knowledge_graph_db)
        self.search_engine = SearchEngine()
        self.concept_extractor = ConceptExtractor()
        self.semantic_indexer = SemanticIndexer()
        
        # Performance thresholds (in seconds)
        self.QUERY_THRESHOLD = 0.1  # 100ms
        self.BULK_OPERATION_THRESHOLD = 1.0  # 1 second
        self.SEARCH_THRESHOLD = 0.05  # 50ms
        
        # Create test datasets of various sizes
        self.small_dataset = self.create_test_concepts(100)
        self.medium_dataset = self.create_test_concepts(1000)
        self.large_dataset = self.create_test_concepts(10000)

    def create_test_concepts(self, count: int) -> List[Concept]:
        """Create test concepts for performance testing."""
        concepts = []
        for i in range(count):
            concept = Concept(
                id=f"test:PerfConcept{i}",
                name=f"PerfConcept{i}",
                namespace="test",
                data_type="monetaryItemType",
                period_type=PeriodType.INSTANT if i % 2 == 0 else PeriodType.DURATION,
                balance_type=BalanceType.DEBIT if i % 3 == 0 else BalanceType.CREDIT,
                abstract=i % 10 == 0,  # 10% abstract concepts
                labels={
                    "standard": f"Performance Concept {i}",
                    "documentation": f"Performance test concept number {i}",
                    "verbose": f"This is a detailed label for performance concept {i}"
                },
                documentation=f"Detailed documentation for performance concept {i}. " * 10,  # Longer text
                references=[],
                taxonomy_source="PERF_TEST"
            )
            concepts.append(concept)
        return concepts

    @pytest.mark.asyncio
    async def test_concept_storage_performance(self):
        """Test concept storage performance with different dataset sizes."""
        datasets = [
            ("small", self.small_dataset),
            ("medium", self.medium_dataset),
            ("large", self.large_dataset)
        ]
        
        performance_results = {}
        
        for dataset_name, concepts in datasets:
            start_time = time.time()
            result = await self.knowledge_graph_db.store_concepts(concepts)
            end_time = time.time()
            
            duration = end_time - start_time
            performance_results[dataset_name] = {
                "duration": duration,
                "concepts_per_second": len(concepts) / duration,
                "success": result
            }
            
            print(f"{dataset_name} dataset ({len(concepts)} concepts): {duration:.3f}s, "
                  f"{performance_results[dataset_name]['concepts_per_second']:.1f} concepts/sec")
        
        # Performance assertions
        assert performance_results["small"]["duration"] < self.BULK_OPERATION_THRESHOLD
        assert performance_results["small"]["concepts_per_second"] > 100  # At least 100 concepts/sec
        assert all(result["success"] for result in performance_results.values())

    @pytest.mark.asyncio
    async def test_query_performance(self):
        """Test query performance with various query types."""
        # First, populate the database
        await self.knowledge_graph_db.store_concepts(self.medium_dataset)
        
        query_types = [
            ("exact_match", "PerfConcept500"),
            ("partial_match", "PerfConcept"),
            ("wildcard", "Perf*"),
            ("complex_filter", {"balance_type": "debit", "period_type": "instant"})
        ]
        
        performance_results = {}
        
        for query_name, query in query_types:
            times = []
            
            # Run each query multiple times for statistical significance
            for _ in range(10):
                start_time = time.time()
                if isinstance(query, str):
                    results = await self.query_engine.search_concepts(query, {})
                else:
                    results = await self.query_engine.search_concepts("", query)
                end_time = time.time()
                
                times.append(end_time - start_time)
            
            avg_time = statistics.mean(times)
            p95_time = statistics.quantiles(times, n=20)[18]  # 95th percentile
            
            performance_results[query_name] = {
                "avg_time": avg_time,
                "p95_time": p95_time,
                "min_time": min(times),
                "max_time": max(times)
            }
            
            print(f"{query_name}: avg={avg_time:.4f}s, p95={p95_time:.4f}s")
        
        # Performance assertions
        for query_name, metrics in performance_results.items():
            assert metrics["avg_time"] < self.QUERY_THRESHOLD, f"{query_name} average time exceeded threshold"
            assert metrics["p95_time"] < self.QUERY_THRESHOLD * 2, f"{query_name} p95 time exceeded threshold"

    @pytest.mark.asyncio
    async def test_concurrent_query_performance(self):
        """Test performance under concurrent query load."""
        # Populate database
        await self.knowledge_graph_db.store_concepts(self.medium_dataset)
        
        async def query_task(query_id: int):
            """Individual query task."""
            start_time = time.time()
            results = await self.query_engine.search_concepts(f"PerfConcept{query_id % 100}", {})
            end_time = time.time()
            return {
                "query_id": query_id,
                "duration": end_time - start_time,
                "result_count": len(results)
            }
        
        # Test different concurrency levels
        concurrency_levels = [1, 5, 10, 20, 50]
        
        for concurrency in concurrency_levels:
            print(f"\nTesting concurrency level: {concurrency}")
            
            # Create concurrent tasks
            tasks = [query_task(i) for i in range(concurrency)]
            
            start_time = time.time()
            results = await asyncio.gather(*tasks)
            end_time = time.time()
            
            total_time = end_time - start_time
            avg_query_time = statistics.mean([r["duration"] for r in results])
            throughput = concurrency / total_time
            
            print(f"Total time: {total_time:.3f}s, Avg query time: {avg_query_time:.4f}s, "
                  f"Throughput: {throughput:.1f} queries/sec")
            
            # Performance assertions
            assert avg_query_time < self.QUERY_THRESHOLD * 2  # Allow some degradation under load
            assert throughput > concurrency * 0.5  # Should maintain reasonable throughput

    def test_semantic_indexing_performance(self):
        """Test semantic indexing performance."""
        datasets = [
            ("small", self.small_dataset),
            ("medium", self.medium_dataset)
        ]
        
        for dataset_name, concepts in datasets:
            start_time = time.time()
            text_index = self.semantic_indexer.build_text_index(concepts)
            end_time = time.time()
            
            indexing_time = end_time - start_time
            concepts_per_second = len(concepts) / indexing_time
            
            print(f"{dataset_name} indexing ({len(concepts)} concepts): {indexing_time:.3f}s, "
                  f"{concepts_per_second:.1f} concepts/sec")
            
            # Performance assertions
            assert indexing_time < self.BULK_OPERATION_THRESHOLD * 2  # Allow more time for indexing
            assert concepts_per_second > 50  # At least 50 concepts/sec for indexing
            assert text_index is not None

    def test_search_performance(self):
        """Test search engine performance."""
        # Build search index
        search_index = self.semantic_indexer.create_search_index(self.medium_dataset)
        
        search_queries = [
            "Performance",
            "Concept",
            "monetary",
            "test concept",
            "detailed documentation"
        ]
        
        for query in search_queries:
            times = []
            
            # Run each search multiple times
            for _ in range(20):
                start_time = time.time()
                results = self.search_engine.search(query, search_index)
                end_time = time.time()
                
                times.append(end_time - start_time)
            
            avg_time = statistics.mean(times)
            p95_time = statistics.quantiles(times, n=20)[18]
            
            print(f"Search '{query}': avg={avg_time:.4f}s, p95={p95_time:.4f}s")
            
            # Performance assertions
            assert avg_time < self.SEARCH_THRESHOLD
            assert p95_time < self.SEARCH_THRESHOLD * 2

    def test_memory_usage_performance(self):
        """Test memory usage under different loads."""
        process = psutil.Process(os.getpid())
        initial_memory = process.memory_info().rss / 1024 / 1024  # MB
        
        memory_checkpoints = {"initial": initial_memory}
        
        # Load small dataset
        self.knowledge_graph_db.store_concepts_sync(self.small_dataset)
        memory_checkpoints["small_dataset"] = process.memory_info().rss / 1024 / 1024
        
        # Load medium dataset
        self.knowledge_graph_db.store_concepts_sync(self.medium_dataset)
        memory_checkpoints["medium_dataset"] = process.memory_info().rss / 1024 / 1024
        
        # Build indexes
        text_index = self.semantic_indexer.build_text_index(self.medium_dataset)
        search_index = self.semantic_indexer.create_search_index(self.medium_dataset)
        memory_checkpoints["with_indexes"] = process.memory_info().rss / 1024 / 1024
        
        # Print memory usage
        for checkpoint, memory in memory_checkpoints.items():
            print(f"Memory at {checkpoint}: {memory:.1f} MB")
        
        # Memory usage assertions
        memory_increase = memory_checkpoints["with_indexes"] - memory_checkpoints["initial"]
        assert memory_increase < 500  # Should not use more than 500MB for test dataset
        
        # Memory should scale reasonably with dataset size
        small_increase = memory_checkpoints["small_dataset"] - memory_checkpoints["initial"]
        medium_increase = memory_checkpoints["medium_dataset"] - memory_checkpoints["small_dataset"]
        
        # Medium dataset is 10x larger, memory increase should be less than 15x
        if small_increase > 0:
            memory_ratio = medium_increase / small_increase
            assert memory_ratio < 15

    @pytest.mark.asyncio
    async def test_relationship_building_performance(self):
        """Test relationship building performance."""
        relationship_builder = RelationshipBuilder()
        
        # Create test relationships
        test_relationships = []
        for i in range(1000):
            relationship = Relationship(
                from_concept=f"test:Concept{i}",
                to_concept=f"test:Concept{i+1}",
                relationship_type="parent-child",
                role="http://www.xbrl.org/2003/role/link",
                order=float(i),
                weight=1.0 if i % 2 == 0 else -1.0,
                preferred_label=None
            )
            test_relationships.append(relationship)
        
        # Test hierarchy building performance
        start_time = time.time()
        hierarchy = relationship_builder.build_presentation_hierarchy(test_relationships)
        end_time = time.time()
        
        building_time = end_time - start_time
        relationships_per_second = len(test_relationships) / building_time
        
        print(f"Relationship building: {building_time:.3f}s, {relationships_per_second:.1f} relationships/sec")
        
        # Performance assertions
        assert building_time < self.BULK_OPERATION_THRESHOLD
        assert relationships_per_second > 500  # At least 500 relationships/sec
        assert hierarchy is not None

    def test_cpu_usage_monitoring(self):
        """Test CPU usage during intensive operations."""
        import threading
        import queue
        
        cpu_usage_queue = queue.Queue()
        
        def monitor_cpu():
            """Monitor CPU usage in background thread."""
            while True:
                try:
                    cpu_percent = psutil.cpu_percent(interval=0.1)
                    cpu_usage_queue.put(cpu_percent)
                except:
                    break
        
        # Start CPU monitoring
        monitor_thread = threading.Thread(target=monitor_cpu, daemon=True)
        monitor_thread.start()
        
        # Perform intensive operation
        start_time = time.time()
        
        # Multiple operations simultaneously
        text_index = self.semantic_indexer.build_text_index(self.large_dataset)
        search_index = self.semantic_indexer.create_search_index(self.large_dataset)
        classified_concepts = self.concept_extractor.classify_concepts(self.large_dataset)
        
        end_time = time.time()
        
        # Collect CPU usage data
        time.sleep(0.2)  # Allow final CPU readings
        cpu_readings = []
        while not cpu_usage_queue.empty():
            cpu_readings.append(cpu_usage_queue.get())
        
        if cpu_readings:
            avg_cpu = statistics.mean(cpu_readings)
            max_cpu = max(cpu_readings)
            
            print(f"CPU usage during intensive operations: avg={avg_cpu:.1f}%, max={max_cpu:.1f}%")
            
            # CPU usage should be reasonable (not constantly at 100%)
            assert avg_cpu < 90  # Average CPU should be below 90%
        
        operation_time = end_time - start_time
        print(f"Intensive operations completed in {operation_time:.3f}s")
        
        # Should complete intensive operations in reasonable time
        assert operation_time < 10.0  # Should complete within 10 seconds

    @pytest.mark.asyncio
    async def test_database_performance_under_load(self):
        """Test database performance under sustained load."""
        # Populate database
        await self.knowledge_graph_db.store_concepts(self.medium_dataset)
        
        # Define different types of database operations
        async def read_operation():
            concept_id = f"test:PerfConcept{time.time_ns() % 1000}"
            return await self.knowledge_graph_db.query_concept(concept_id)
        
        async def search_operation():
            return await self.query_engine.search_concepts("PerfConcept", {"limit": 10})
        
        async def relationship_query():
            concept_id = f"test:PerfConcept{time.time_ns() % 1000}"
            return await self.knowledge_graph_db.query_relationships(concept_id, "parent-child")
        
        # Run sustained load test
        operations = [read_operation, search_operation, relationship_query]
        duration = 5  # Run for 5 seconds
        
        start_time = time.time()
        completed_operations = 0
        errors = 0
        
        while time.time() - start_time < duration:
            # Run operations concurrently
            tasks = [op() for op in operations]
            try:
                await asyncio.gather(*tasks)
                completed_operations += len(tasks)
            except Exception as e:
                errors += 1
                print(f"Error during load test: {e}")
        
        total_time = time.time() - start_time
        operations_per_second = completed_operations / total_time
        error_rate = errors / (completed_operations + errors) if (completed_operations + errors) > 0 else 0
        
        print(f"Load test results: {operations_per_second:.1f} ops/sec, {error_rate:.2%} error rate")
        
        # Performance assertions
        assert operations_per_second > 10  # At least 10 operations per second
        assert error_rate < 0.05  # Less than 5% error rate


@pytest.mark.slow
class TestScalabilityTests:
    """Test system scalability with increasing data sizes."""

    def test_linear_scaling_performance(self):
        """Test that performance scales linearly with data size."""
        concept_extractor = ConceptExtractor()
        
        # Test with different dataset sizes
        sizes = [100, 500, 1000, 2000]
        performance_data = []
        
        for size in sizes:
            concepts = []
            for i in range(size):
                concept = Concept(
                    id=f"scale:Concept{i}",
                    name=f"ScaleConcept{i}",
                    namespace="scale",
                    data_type="monetaryItemType",
                    period_type=PeriodType.INSTANT,
                    balance_type=BalanceType.DEBIT,
                    abstract=False,
                    labels={"standard": f"Scale Concept {i}"},
                    documentation=f"Scalability test concept {i}",
                    references=[],
                    taxonomy_source="SCALE_TEST"
                )
                concepts.append(concept)
            
            start_time = time.time()
            classified = concept_extractor.classify_concepts(concepts)
            end_time = time.time()
            
            duration = end_time - start_time
            concepts_per_second = size / duration
            
            performance_data.append({
                "size": size,
                "duration": duration,
                "concepts_per_second": concepts_per_second
            })
            
            print(f"Size {size}: {duration:.3f}s, {concepts_per_second:.1f} concepts/sec")
        
        # Check that performance doesn't degrade significantly
        # (allowing for some variance due to system factors)
        throughputs = [data["concepts_per_second"] for data in performance_data]
        min_throughput = min(throughputs)
        max_throughput = max(throughputs)
        
        # Throughput variance should be within reasonable bounds
        throughput_ratio = max_throughput / min_throughput
        assert throughput_ratio < 3.0  # Max 3x difference in throughput

    @pytest.mark.asyncio
    async def test_memory_scaling(self):
        """Test memory usage scaling with data size."""
        knowledge_graph_db = KnowledgeGraphDB(":memory:")
        process = psutil.Process(os.getpid())
        
        sizes = [100, 500, 1000]
        memory_data = []
        
        for size in sizes:
            # Create concepts
            concepts = []
            for i in range(size):
                concept = Concept(
                    id=f"memory:Concept{i}",
                    name=f"MemoryConcept{i}",
                    namespace="memory",
                    data_type="monetaryItemType",
                    period_type=PeriodType.INSTANT,
                    balance_type=BalanceType.DEBIT,
                    abstract=False,
                    labels={"standard": f"Memory Concept {i}"},
                    documentation=f"Memory test concept {i}",
                    references=[],
                    taxonomy_source="MEMORY_TEST"
                )
                concepts.append(concept)
            
            # Measure memory before and after storage
            memory_before = process.memory_info().rss / 1024 / 1024  # MB
            await knowledge_graph_db.store_concepts(concepts)
            memory_after = process.memory_info().rss / 1024 / 1024  # MB
            
            memory_increase = memory_after - memory_before
            memory_per_concept = memory_increase / size if size > 0 else 0
            
            memory_data.append({
                "size": size,
                "memory_increase": memory_increase,
                "memory_per_concept": memory_per_concept
            })
            
            print(f"Size {size}: {memory_increase:.1f}MB increase, "
                  f"{memory_per_concept:.3f}MB per concept")
        
        # Memory per concept should be relatively consistent
        memory_per_concept_values = [data["memory_per_concept"] for data in memory_data if data["memory_per_concept"] > 0]
        if memory_per_concept_values:
            avg_memory_per_concept = statistics.mean(memory_per_concept_values)
            
            # Each concept should use reasonable amount of memory
            assert avg_memory_per_concept < 1.0  # Less than 1MB per concept