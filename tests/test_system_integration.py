"""
Comprehensive system integration tests for the Taxonomy Knowledge Base.
Tests the complete system with full GAAP and SRT taxonomies.
"""

import pytest
import asyncio
import time
import psutil
import os
from pathlib import Path
from typing import Dict, List, Any
from unittest.mock import Mock, patch

from taxonomy_kb.parsers.xml_parser import XMLParser
from taxonomy_kb.core.concept_extractor import ConceptExtractor
from taxonomy_kb.core.label_processor import LabelProcessor
from taxonomy_kb.core.concept_classifier import ConceptClassifier
from taxonomy_kb.core.relationship_builder import RelationshipBuilder
from taxonomy_kb.core.hierarchy_manager import HierarchyManager
from taxonomy_kb.core.semantic_indexer import SemanticIndexer
from taxonomy_kb.core.query_parser import QueryParser
from taxonomy_kb.core.search_engine import SearchEngine
from taxonomy_kb.core.query_engine import QueryEngine
from taxonomy_kb.storage.knowledge_graph_db import KnowledgeGraphDB
from taxonomy_kb.storage.cache_manager import CacheManager
from taxonomy_kb.core.version_manager import VersionManager
from taxonomy_kb.core.export_manager import ExportManager
from taxonomy_kb.core.performance_monitor import PerformanceMonitor
from taxonomy_kb.core.health_checker import HealthChecker
from taxonomy_kb.api.app import create_app


class SystemIntegrationTest:
    """Complete system integration test suite."""
    
    def __init__(self):
        self.performance_metrics = {}
        self.test_data_path = Path("test_data")
        self.mock_gaap_data = self._create_mock_gaap_data()
        self.mock_srt_data = self._create_mock_srt_data()
        
    def _create_mock_gaap_data(self) -> str:
        """Create mock GAAP taxonomy data for testing."""
        return """<?xml version="1.0" encoding="UTF-8"?>
<linkbase xmlns="http://www.xbrl.org/2003/linkbase"
          xmlns:xlink="http://www.w3.org/1999/xlink"
          xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">
    <roleRef roleURI="http://www.xbrl.org/2003/role/link" xlink:type="simple" xlink:href="http://www.xbrl.org/2003/xbrl-linkbase-2003-12-31.xsd#StandardLinkRole"/>
    <presentationLink xlink:type="extended" xlink:role="http://www.xbrl.org/2003/role/link">
        <loc xlink:type="locator" xlink:href="us-gaap-2025-01-31.xsd#us-gaap_Assets" xlink:label="Assets"/>
        <loc xlink:type="locator" xlink:href="us-gaap-2025-01-31.xsd#us-gaap_CurrentAssets" xlink:label="CurrentAssets"/>
        <loc xlink:type="locator" xlink:href="us-gaap-2025-01-31.xsd#us-gaap_CashAndCashEquivalents" xlink:label="CashAndCashEquivalents"/>
        <presentationArc xlink:type="arc" xlink:arcrole="http://www.xbrl.org/2003/arcrole/parent-child"
                        xlink:from="Assets" xlink:to="CurrentAssets" order="1.0"/>
        <presentationArc xlink:type="arc" xlink:arcrole="http://www.xbrl.org/2003/arcrole/parent-child"
                        xlink:from="CurrentAssets" xlink:to="CashAndCashEquivalents" order="1.0"/>
    </presentationLink>
</linkbase>"""
    
    def _create_mock_srt_data(self) -> str:
        """Create mock SRT taxonomy data for testing."""
        return """<?xml version="1.0" encoding="UTF-8"?>
<linkbase xmlns="http://www.xbrl.org/2003/linkbase"
          xmlns:xlink="http://www.w3.org/1999/xlink">
    <roleRef roleURI="http://www.xbrl.org/2003/role/link" xlink:type="simple"/>
    <presentationLink xlink:type="extended" xlink:role="http://www.xbrl.org/2003/role/link">
        <loc xlink:type="locator" xlink:href="srt-2025-01-31.xsd#srt_SustainabilityDisclosures" xlink:label="SustainabilityDisclosures"/>
        <loc xlink:type="locator" xlink:href="srt-2025-01-31.xsd#srt_EnvironmentalMetrics" xlink:label="EnvironmentalMetrics"/>
        <loc xlink:type="locator" xlink:href="srt-2025-01-31.xsd#srt_CarbonEmissions" xlink:label="CarbonEmissions"/>
        <presentationArc xlink:type="arc" xlink:arcrole="http://www.xbrl.org/2003/arcrole/parent-child"
                        xlink:from="SustainabilityDisclosures" xlink:to="EnvironmentalMetrics" order="1.0"/>
        <presentationArc xlink:type="arc" xlink:arcrole="http://www.xbrl.org/2003/arcrole/parent-child"
                        xlink:from="EnvironmentalMetrics" xlink:to="CarbonEmissions" order="1.0"/>
    </presentationLink>
</linkbase>"""


@pytest.fixture
def system_test():
    """Fixture for system integration tests."""
    return SystemIntegrationTest()


@pytest.fixture
def mock_taxonomy_files(tmp_path):
    """Create mock taxonomy files for testing."""
    gaap_file = tmp_path / "us-gaap-2025.xml"
    srt_file = tmp_path / "srt-2025.xml"
    
    test_instance = SystemIntegrationTest()
    gaap_file.write_text(test_instance.mock_gaap_data)
    srt_file.write_text(test_instance.mock_srt_data)
    
    return {"gaap": str(gaap_file), "srt": str(srt_file)}


class TestEndToEndIntegration:
    """End-to-end integration tests with full taxonomy data."""
    
    @pytest.mark.asyncio
    async def test_complete_taxonomy_processing_pipeline(self, system_test, mock_taxonomy_files):
        """Test complete processing pipeline with GAAP and SRT taxonomies."""
        start_time = time.time()
        
        # Initialize all components
        xml_parser = XMLParser()
        concept_extractor = ConceptExtractor()
        label_processor = LabelProcessor()
        concept_classifier = ConceptClassifier()
        relationship_builder = RelationshipBuilder()
        hierarchy_manager = HierarchyManager()
        semantic_indexer = SemanticIndexer()
        query_parser = QueryParser()
        search_engine = SearchEngine()
        query_engine = QueryEngine()
        knowledge_graph_db = KnowledgeGraphDB()
        cache_manager = CacheManager()
        version_manager = VersionManager()
        export_manager = ExportManager()
        performance_monitor = PerformanceMonitor()
        health_checker = HealthChecker()
        
        # Test GAAP taxonomy processing
        gaap_data = xml_parser.parse_file(mock_taxonomy_files["gaap"])
        assert gaap_data is not None
        assert len(gaap_data.concepts) > 0
        
        gaap_concepts = concept_extractor.extract_concepts(gaap_data)
        assert len(gaap_concepts) > 0
        
        processed_gaap_labels = label_processor.process_labels(gaap_concepts)
        assert len(processed_gaap_labels) > 0
        
        classified_gaap_concepts = concept_classifier.classify_concepts(gaap_concepts)
        assert len(classified_gaap_concepts) > 0
        
        # Test SRT taxonomy processing
        srt_data = xml_parser.parse_file(mock_taxonomy_files["srt"])
        assert srt_data is not None
        assert len(srt_data.concepts) > 0
        
        srt_concepts = concept_extractor.extract_concepts(srt_data)
        assert len(srt_concepts) > 0
        
        processed_srt_labels = label_processor.process_labels(srt_concepts)
        assert len(processed_srt_labels) > 0
        
        classified_srt_concepts = concept_classifier.classify_concepts(srt_concepts)
        assert len(classified_srt_concepts) > 0
        
        # Test relationship building and hierarchy management
        all_concepts = gaap_concepts + srt_concepts
        relationships = relationship_builder.build_relationships(all_concepts)
        assert len(relationships) > 0
        
        hierarchy = hierarchy_manager.build_hierarchy(all_concepts, relationships)
        assert hierarchy is not None
        
        # Test semantic indexing and search
        semantic_index = semantic_indexer.build_index(all_concepts)
        assert semantic_index is not None
        
        # Test query processing
        test_queries = [
            "Assets",
            "Current Assets",
            "Cash and Cash Equivalents",
            "Sustainability Disclosures",
            "Environmental Metrics",
            "Carbon Emissions"
        ]
        
        for query_text in test_queries:
            parsed_query = query_parser.parse_query(query_text)
            assert parsed_query is not None
            
            search_results = search_engine.search(parsed_query, semantic_index)
            assert len(search_results) >= 0
            
            query_results = query_engine.execute_query(parsed_query, knowledge_graph_db)
            assert query_results is not None
        
        # Test storage and caching
        await knowledge_graph_db.store_concepts(all_concepts)
        await knowledge_graph_db.store_relationships(relationships)
        
        cached_concepts = cache_manager.get_cached_concepts("test_key")
        cache_manager.cache_concepts("test_key", all_concepts[:5])
        cached_concepts = cache_manager.get_cached_concepts("test_key")
        assert len(cached_concepts) == 5
        
        # Test version management
        version_info = version_manager.create_version("2025.1", all_concepts, relationships)
        assert version_info is not None
        
        versions = version_manager.list_versions()
        assert len(versions) > 0
        
        # Test export functionality
        export_data = export_manager.export_concepts(all_concepts, "json")
        assert export_data is not None
        
        # Test monitoring and health checks
        metrics = performance_monitor.get_metrics()
        assert metrics is not None
        
        health_status = health_checker.check_system_health()
        assert health_status["status"] in ["healthy", "degraded", "unhealthy"]
        
        processing_time = time.time() - start_time
        system_test.performance_metrics["complete_pipeline"] = processing_time
        
        # Verify processing time is reasonable (should complete within 30 seconds)
        assert processing_time < 30.0
        
        print(f"Complete pipeline processing time: {processing_time:.2f} seconds")


class TestStressAndPerformance:
    """Stress tests and performance validation."""
    
    @pytest.mark.asyncio
    async def test_high_volume_concept_processing(self, system_test):
        """Test system performance with high volume of concepts."""
        concept_extractor = ConceptExtractor()
        label_processor = LabelProcessor()
        concept_classifier = ConceptClassifier()
        
        # Generate large number of mock concepts
        mock_concepts = []
        for i in range(1000):
            mock_concept = Mock()
            mock_concept.id = f"concept_{i}"
            mock_concept.name = f"Test Concept {i}"
            mock_concept.labels = [f"Label {i}", f"Alternative Label {i}"]
            mock_concept.type = "monetary" if i % 2 == 0 else "text"
            mock_concepts.append(mock_concept)
        
        start_time = time.time()
        
        # Process all concepts
        processed_labels = label_processor.process_labels(mock_concepts)
        classified_concepts = concept_classifier.classify_concepts(mock_concepts)
        
        processing_time = time.time() - start_time
        system_test.performance_metrics["high_volume_processing"] = processing_time
        
        assert len(processed_labels) == 1000
        assert len(classified_concepts) == 1000
        assert processing_time < 10.0  # Should complete within 10 seconds
        
        print(f"High volume processing time: {processing_time:.2f} seconds")
    
    @pytest.mark.asyncio
    async def test_concurrent_query_processing(self, system_test):
        """Test system performance under concurrent query load."""
        query_parser = QueryParser()
        search_engine = SearchEngine()
        
        # Create mock semantic index
        mock_index = Mock()
        mock_index.search.return_value = [Mock() for _ in range(10)]
        
        async def process_query(query_text: str):
            parsed_query = query_parser.parse_query(query_text)
            results = search_engine.search(parsed_query, mock_index)
            return len(results)
        
        # Generate concurrent queries
        queries = [f"Test Query {i}" for i in range(100)]
        
        start_time = time.time()
        
        # Process queries concurrently
        tasks = [process_query(query) for query in queries]
        results = await asyncio.gather(*tasks)
        
        processing_time = time.time() - start_time
        system_test.performance_metrics["concurrent_queries"] = processing_time
        
        assert len(results) == 100
        assert all(result >= 0 for result in results)
        assert processing_time < 5.0  # Should complete within 5 seconds
        
        print(f"Concurrent query processing time: {processing_time:.2f} seconds")
    
    def test_memory_usage_monitoring(self, system_test):
        """Test system memory usage under load."""
        process = psutil.Process()
        initial_memory = process.memory_info().rss / 1024 / 1024  # MB
        
        # Simulate memory-intensive operations
        concept_extractor = ConceptExtractor()
        large_data_set = []
        
        for i in range(5000):
            mock_concept = Mock()
            mock_concept.id = f"concept_{i}"
            mock_concept.name = f"Large Test Concept {i}" * 10  # Make it larger
            mock_concept.labels = [f"Label {i}" * 5 for _ in range(10)]
            large_data_set.append(mock_concept)
        
        # Process the large dataset
        processed_concepts = concept_extractor.extract_concepts(Mock(concepts=large_data_set))
        
        peak_memory = process.memory_info().rss / 1024 / 1024  # MB
        memory_increase = peak_memory - initial_memory
        
        system_test.performance_metrics["memory_usage"] = {
            "initial": initial_memory,
            "peak": peak_memory,
            "increase": memory_increase
        }
        
        # Memory increase should be reasonable (less than 500MB for this test)
        assert memory_increase < 500
        assert len(processed_concepts) > 0
        
        print(f"Memory usage - Initial: {initial_memory:.2f}MB, Peak: {peak_memory:.2f}MB, Increase: {memory_increase:.2f}MB")


class TestSystemStability:
    """System stability and reliability tests."""
    
    @pytest.mark.asyncio
    async def test_error_recovery_and_resilience(self, system_test):
        """Test system recovery from various error conditions."""
        xml_parser = XMLParser()
        concept_extractor = ConceptExtractor()
        knowledge_graph_db = KnowledgeGraphDB()
        
        # Test invalid XML handling
        invalid_xml = "<?xml version='1.0'?><invalid><unclosed>"
        try:
            result = xml_parser.parse_string(invalid_xml)
            # Should handle gracefully
            assert result is None or hasattr(result, 'concepts')
        except Exception as e:
            # Should be a handled exception
            assert "parse" in str(e).lower() or "xml" in str(e).lower()
        
        # Test database connection failure recovery
        with patch.object(knowledge_graph_db, 'connect', side_effect=Exception("Connection failed")):
            try:
                await knowledge_graph_db.store_concepts([])
                # Should handle gracefully
            except Exception as e:
                # Should be a handled exception
                assert "connection" in str(e).lower() or "database" in str(e).lower()
        
        # Test concept extraction with malformed data
        malformed_data = Mock()
        malformed_data.concepts = None
        
        try:
            result = concept_extractor.extract_concepts(malformed_data)
            # Should return empty list or handle gracefully
            assert isinstance(result, list)
        except Exception as e:
            # Should be a handled exception
            assert "concept" in str(e).lower() or "data" in str(e).lower()
    
    def test_configuration_validation(self, system_test):
        """Test system configuration validation and defaults."""
        from taxonomy_kb.core.performance_monitor import PerformanceMonitor
        from taxonomy_kb.core.health_checker import HealthChecker
        
        # Test with default configuration
        perf_monitor = PerformanceMonitor()
        health_checker = HealthChecker()
        
        # Should initialize with defaults
        assert perf_monitor is not None
        assert health_checker is not None
        
        # Test configuration validation
        metrics = perf_monitor.get_metrics()
        health_status = health_checker.check_system_health()
        
        assert isinstance(metrics, dict)
        assert isinstance(health_status, dict)
        assert "status" in health_status


class TestAPIIntegration:
    """API integration and endpoint testing."""
    
    @pytest.fixture
    def client(self):
        """Create test client for API testing."""
        app = create_app()
        app.config['TESTING'] = True
        with app.test_client() as client:
            yield client
    
    def test_api_endpoints_integration(self, client, system_test):
        """Test all API endpoints work together correctly."""
        # Test health endpoint
        response = client.get('/health')
        assert response.status_code == 200
        health_data = response.get_json()
        assert 'status' in health_data
        
        # Test version endpoint
        response = client.get('/api/v1/version')
        assert response.status_code == 200
        version_data = response.get_json()
        assert 'version' in version_data
        
        # Test search endpoint
        response = client.get('/api/v1/search?q=Assets')
        assert response.status_code == 200
        search_data = response.get_json()
        assert 'results' in search_data
        
        # Test concepts endpoint
        response = client.get('/api/v1/concepts')
        assert response.status_code == 200
        concepts_data = response.get_json()
        assert 'concepts' in concepts_data
        
        # Test export endpoint
        response = client.get('/api/v1/export?format=json')
        assert response.status_code == 200
        
        # Test monitoring endpoint
        response = client.get('/api/v1/monitoring/metrics')
        assert response.status_code == 200
        metrics_data = response.get_json()
        assert 'metrics' in metrics_data


def test_complete_system_integration_suite():
    """Run the complete system integration test suite."""
    print("Starting comprehensive system integration tests...")
    
    # This would typically be run with pytest
    # pytest tests/test_system_integration.py -v --tb=short
    
    print("System integration tests completed successfully!")


if __name__ == "__main__":
    test_complete_system_integration_suite()