"""HTTP client for Taxonomy Knowledge Base API."""

import asyncio
import logging
from typing import Any, Dict, List, Optional
from urllib.parse import urljoin

import httpx
from pydantic import BaseModel

from .config import config


logger = logging.getLogger(__name__)


class APIError(Exception):
    """Base exception for API errors."""
    
    def __init__(self, message: str, status_code: Optional[int] = None, details: Optional[Dict] = None):
        super().__init__(message)
        self.status_code = status_code
        self.details = details or {}


class ConceptNotFoundError(APIError):
    """Raised when a concept is not found."""
    pass


class ValidationError(APIError):
    """Raised when request validation fails."""
    pass


class ServiceUnavailableError(APIError):
    """Raised when the API service is unavailable."""
    pass


class TaxonomyAPIClient:
    """Async HTTP client for Taxonomy Knowledge Base API."""
    
    def __init__(
        self,
        base_url: Optional[str] = None,
        timeout: Optional[int] = None,
        max_retries: Optional[int] = None
    ):
        self.base_url = base_url or config.api_base_url
        self.timeout = timeout or config.api_timeout
        self.max_retries = max_retries or config.api_retries
        
        # Ensure base URL ends with /
        if not self.base_url.endswith('/'):
            self.base_url += '/'
            
        self._client: Optional[httpx.AsyncClient] = None
        
    async def __aenter__(self):
        """Async context manager entry."""
        await self._ensure_client()
        return self
        
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Async context manager exit."""
        if self._client:
            await self._client.aclose()
            self._client = None
    
    async def _ensure_client(self) -> httpx.AsyncClient:
        """Ensure HTTP client is initialized."""
        if self._client is None:
            self._client = httpx.AsyncClient(
                timeout=httpx.Timeout(self.timeout),
                limits=httpx.Limits(
                    max_connections=config.max_concurrent_requests,
                    max_keepalive_connections=5
                )
            )
        return self._client
    
    async def _make_request(
        self,
        method: str,
        endpoint: str,
        params: Optional[Dict[str, Any]] = None,
        json_data: Optional[Dict[str, Any]] = None,
        retries: Optional[int] = None
    ) -> Dict[str, Any]:
        """Make HTTP request with retry logic and error handling."""
        if retries is None:
            retries = self.max_retries
            
        url = urljoin(self.base_url, endpoint.lstrip('/'))
        client = await self._ensure_client()
        
        last_exception = None
        
        for attempt in range(retries + 1):
            try:
                logger.debug(f"Making {method} request to {url} (attempt {attempt + 1})")
                
                response = await client.request(
                    method=method,
                    url=url,
                    params=params,
                    json=json_data
                )
                
                # Handle different status codes
                if response.status_code == 200:
                    return response.json()
                elif response.status_code == 404:
                    error_data = self._parse_error_response(response)
                    raise ConceptNotFoundError(
                        error_data.get('message', 'Resource not found'),
                        status_code=404,
                        details=error_data
                    )
                elif response.status_code == 400:
                    error_data = self._parse_error_response(response)
                    raise ValidationError(
                        error_data.get('message', 'Invalid request'),
                        status_code=400,
                        details=error_data
                    )
                elif response.status_code >= 500:
                    error_data = self._parse_error_response(response)
                    raise ServiceUnavailableError(
                        error_data.get('message', 'Service unavailable'),
                        status_code=response.status_code,
                        details=error_data
                    )
                else:
                    # Other client errors
                    error_data = self._parse_error_response(response)
                    raise APIError(
                        error_data.get('message', f'HTTP {response.status_code}'),
                        status_code=response.status_code,
                        details=error_data
                    )
                    
            except httpx.TimeoutException as e:
                last_exception = ServiceUnavailableError(
                    f"Request timeout after {self.timeout}s",
                    details={'timeout': self.timeout}
                )
                logger.warning(f"Request timeout on attempt {attempt + 1}: {e}")
                
            except httpx.ConnectError as e:
                last_exception = ServiceUnavailableError(
                    f"Connection failed to {self.base_url}",
                    details={'base_url': self.base_url}
                )
                logger.warning(f"Connection error on attempt {attempt + 1}: {e}")
                
            except (ConceptNotFoundError, ValidationError, APIError):
                # Don't retry these errors
                raise
                
            except Exception as e:
                last_exception = APIError(f"Unexpected error: {str(e)}")
                logger.error(f"Unexpected error on attempt {attempt + 1}: {e}")
            
            # Wait before retry (exponential backoff)
            if attempt < retries:
                wait_time = 2 ** attempt
                logger.debug(f"Waiting {wait_time}s before retry")
                await asyncio.sleep(wait_time)
        
        # All retries exhausted
        if last_exception:
            raise last_exception
        else:
            raise APIError("All retry attempts failed")
    
    def _parse_error_response(self, response: httpx.Response) -> Dict[str, Any]:
        """Parse error response from API."""
        try:
            return response.json()
        except Exception:
            return {
                'message': response.text or f'HTTP {response.status_code}',
                'status_code': response.status_code
            }
    
    async def search_concepts(self, query: str, limit: int = 10) -> Dict[str, Any]:
        """Search for concepts using natural language."""
        return await self._make_request(
            'GET',
            '/api/v1/agent/search/simple',
            params={'q': query, 'limit': limit}
        )
    
    async def get_concept_details(
        self,
        concept_id: str,
        include_related: bool = False,
        include_hierarchy: bool = False,
        include_calculations: bool = False
    ) -> Dict[str, Any]:
        """Get detailed information about a concept."""
        params = {
            'include_related': include_related,
            'include_hierarchy': include_hierarchy,
            'include_calculations': include_calculations
        }
        return await self._make_request(
            'GET',
            f'/api/v1/agent/concept/{concept_id}',
            params=params
        )
    
    async def query_relationships(
        self,
        concept_id: str,
        relationship_type: Optional[str] = None
    ) -> Dict[str, Any]:
        """Query relationships for a concept."""
        params = {}
        if relationship_type:
            params['relationship_type'] = relationship_type
            
        return await self._make_request(
            'GET',
            f'/api/v1/relationships/{concept_id}',
            params=params
        )
    
    async def validate_calculation(
        self,
        parent_concept: str,
        child_concepts: List[str]
    ) -> Dict[str, Any]:
        """Validate calculation relationships."""
        children_str = ','.join(child_concepts)
        return await self._make_request(
            'GET',
            '/api/v1/agent/validate/calculation',
            params={
                'parent': parent_concept,
                'children': children_str
            }
        )
    
    async def explain_concept(self, concept_id: str) -> Dict[str, Any]:
        """Get natural language explanation of a concept."""
        return await self._make_request(
            'GET',
            f'/api/v1/agent/explain/concept/{concept_id}'
        )
    
    async def natural_language_query(
        self,
        query: str,
        max_results: int = 10,
        include_explanations: bool = True
    ) -> Dict[str, Any]:
        """Execute complex natural language query."""
        json_data = {
            'query': query,
            'max_results': max_results,
            'include_explanations': include_explanations
        }
        return await self._make_request(
            'POST',
            '/api/v1/agent/query',
            json_data=json_data
        )
    
    async def health_check(self) -> Dict[str, Any]:
        """Check API health status."""
        return await self._make_request('GET', '/health')


# Global client instance
_global_client: Optional[TaxonomyAPIClient] = None


async def get_client() -> TaxonomyAPIClient:
    """Get or create global client instance."""
    global _global_client
    if _global_client is None:
        _global_client = TaxonomyAPIClient()
    return _global_client