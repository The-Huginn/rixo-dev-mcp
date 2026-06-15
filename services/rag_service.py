import logging
import os
from typing import Any, Dict, List, Optional

import httpx

logger = logging.getLogger(__name__)


class RAGService:
    def __init__(self):
        self.base_url = os.getenv("CODE_GRAPH_RAG_HOST", "http://rixo-code-graph-rag:8000")
        self.timeout = int(os.getenv("CODE_GRAPH_RAG_TIMEOUT", "180"))
        logger.info(f"RAGService initialized with base_url: {self.base_url}")

    async def get_repositories(self) -> List[str]:
        url = f"{self.base_url}/repositories"
        logger.info(f"Fetching repositories from: {url}")

        try:
            async with httpx.AsyncClient() as client:
                response = await client.get(url, timeout=self.timeout)
                response.raise_for_status()
                repos = response.json()
                logger.info(f"Retrieved {len(repos)} repositories")
                return repos
        except httpx.HTTPStatusError as e:
            logger.error(f"Failed to fetch repositories: {e}")
            raise Exception(f"Failed to fetch repositories: {e}") from e
        except httpx.RequestError as e:
            logger.error(f"Failed to fetch repositories: {e}")
            raise Exception(f"Failed to fetch repositories: {e}") from e

    async def query_codebase(
        self,
        query: str,
        query_context: Optional[str] = None,
        repo_name: Optional[str] = None,
        time_budget: Optional[int] = None
    ) -> Dict[str, Any]:
        if repo_name:
            logger.info(f"Verifying repository '{repo_name}' exists in index")
            indexed_repos = await self.get_repositories()
            if repo_name not in indexed_repos:
                available = ", ".join(indexed_repos) if indexed_repos else "none"
                error_msg = (
                    f"Repository '{repo_name}' not found in RAG index. "
                    f"Available repositories: {available}"
                )
                logger.error(error_msg)
                raise Exception(error_msg)
            logger.info(f"Repository '{repo_name}' verified in index")

        url = f"{self.base_url}/query/rag"
        payload = {
            "query": query,
            "repo_name": repo_name,
        }
        if query_context is not None:
            payload["query_context"] = query_context
        if time_budget is not None:
            payload["time_budget"] = time_budget

        # Use time_budget + 2min buffer for HTTP timeout (agent needs time to finalize after budget expires)
        request_timeout = (time_budget + 120) if time_budget else self.timeout
        logger.info(f"Sending RAG query: '{query}' (repo_name: {repo_name or 'None'}, time_budget: {time_budget or 'None'}, has_context: {query_context is not None}, http_timeout: {request_timeout}s)")

        try:
            async with httpx.AsyncClient() as client:
                response = await client.post(url, json=payload, timeout=request_timeout)
                response.raise_for_status()
                result = response.json()
                metrics = result.get("metrics")
                if metrics:
                    logger.info(
                        f"RAG query completed: duration={metrics.get('duration_ms')}ms, "
                        f"tokens={metrics.get('llm_tokens')}, cache_hit={metrics.get('cache_hit')}"
                    )
                else:
                    logger.info("RAG query completed successfully")
                return result
        except httpx.HTTPStatusError as e:
            logger.error(f"RAG query failed: {e}")
            raise Exception(f"RAG query failed: {e}") from e
        except httpx.RequestError as e:
            logger.error(f"RAG query failed: {e}")
            raise Exception(f"RAG query failed: {e}") from e

    async def query_cypher(
        self,
        query: str,
        repo_name: Optional[str] = None,
        max_retries: Optional[int] = None
    ) -> Dict[str, Any]:
        """
        Query the knowledge graph using natural language with automatic Cypher translation.

        This translates natural language to Cypher, executes the query, and automatically
        retries with error feedback if execution fails. Use this for direct database queries
        without full RAG agent capabilities.

        Args:
            query: Natural language query to translate to Cypher
            repo_name: Optional repository name to filter results (e.g., 'rixo-service-b')
            max_retries: Optional maximum retry attempts (default from server config)

        Returns:
            Dict with query, cypher_query, repo_name, results, count, attempts, success, error
        """
        if repo_name:
            logger.info(f"Verifying repository '{repo_name}' exists in index")
            indexed_repos = await self.get_repositories()
            if repo_name not in indexed_repos:
                available = ", ".join(indexed_repos) if indexed_repos else "none"
                error_msg = (
                    f"Repository '{repo_name}' not found in RAG index. "
                    f"Available repositories: {available}"
                )
                logger.error(error_msg)
                raise Exception(error_msg)
            logger.info(f"Repository '{repo_name}' verified in index")

        url = f"{self.base_url}/query/cypher"
        payload: Dict[str, Any] = {
            "query": query,
        }
        if repo_name is not None:
            payload["repo_name"] = repo_name
        if max_retries is not None:
            payload["max_retries"] = max_retries

        logger.info(f"Sending Cypher query: '{query}' (repo_name: {repo_name or 'None'}, max_retries: {max_retries or 'default'})")

        try:
            async with httpx.AsyncClient() as client:
                response = await client.post(url, json=payload, timeout=self.timeout)
                response.raise_for_status()
                result = response.json()
                metrics = result.get("metrics")
                if metrics:
                    logger.info(
                        f"Cypher query completed: success={result.get('success')}, "
                        f"attempts={result.get('attempts')}, count={result.get('count')}, "
                        f"duration={metrics.get('duration_ms')}ms, "
                        f"tokens={metrics.get('llm_tokens')}, cache_hit={metrics.get('cache_hit')}"
                    )
                else:
                    logger.info(f"Cypher query completed: success={result.get('success')}, attempts={result.get('attempts')}, count={result.get('count')}")
                return result
        except httpx.HTTPStatusError as e:
            logger.error(f"Cypher query failed: {e}")
            raise Exception(f"Cypher query failed: {e}") from e
        except httpx.RequestError as e:
            logger.error(f"Cypher query failed: {e}")
            raise Exception(f"Cypher query failed: {e}") from e
