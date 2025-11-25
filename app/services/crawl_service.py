import asyncio
import logging
from typing import Optional, Dict, Any, List
from crawl4ai import AsyncWebCrawler, BrowserConfig, CrawlerRunConfig, CacheMode

logger = logging.getLogger(__name__)


class WebCrawlService:
    """Service for crawling web pages using crawl4ai."""
    
    def __init__(self):
        self.browser_config = BrowserConfig(
            headless=True,
            java_script_enabled=True,
            viewport_width=1280,
            viewport_height=720
        )
    
    async def crawl_url(
        self,
        url: str,
        wait_for_selector: Optional[str] = None,
        execute_js: Optional[str] = None,
        timeout: int = 30000
    ) -> Dict[str, Any]:
        """
        Crawl a single URL and return markdown content.
        
        Args:
            url: The URL to crawl
            wait_for_selector: Optional CSS selector to wait for before scraping
            execute_js: Optional JavaScript code to execute before scraping
            timeout: Timeout in milliseconds
            
        Returns:
            Dictionary with crawl results including markdown content, html, and metadata
        """
        try:
            config_kwargs: Dict[str, Any] = {
                "cache_mode": CacheMode.BYPASS,
                "page_timeout": timeout
            }
            if wait_for_selector:
                config_kwargs["wait_for"] = wait_for_selector
            if execute_js:
                config_kwargs["js_code"] = execute_js
                
            run_config = CrawlerRunConfig(**config_kwargs)
            
            async with AsyncWebCrawler(config=self.browser_config) as crawler:
                result = await crawler.arun(url=url, config=run_config)
                
                if not result.success:
                    error_msg = getattr(result, 'error_message', None) or "Unknown error"
                    return {
                        "success": False,
                        "url": url,
                        "error": error_msg,
                        "markdown": None,
                        "html": None,
                        "metadata": {}
                    }
                
                links_count = 0
                if hasattr(result, 'links') and result.links:
                    internal = result.links.get("internal", []) if isinstance(result.links, dict) else []
                    external = result.links.get("external", []) if isinstance(result.links, dict) else []
                    links_count = len(internal) + len(external)
                
                return {
                    "success": True,
                    "url": result.url,
                    "markdown": result.markdown,
                    "html": getattr(result, 'html', None),
                    "cleaned_html": getattr(result, 'cleaned_html', None),
                    "title": self._extract_title(result),
                    "metadata": {
                        "status_code": getattr(result, 'status_code', None),
                        "content_length": len(result.markdown) if result.markdown else 0,
                        "links_count": links_count
                    }
                }
                
        except Exception as e:
            logger.error(f"Error crawling URL {url}: {e}")
            return {
                "success": False,
                "url": url,
                "error": str(e),
                "markdown": None,
                "html": None,
                "metadata": {}
            }
    
    async def crawl_multiple_urls(
        self,
        urls: List[str],
        wait_for_selector: Optional[str] = None,
        execute_js: Optional[str] = None,
        timeout: int = 30000
    ) -> List[Dict[str, Any]]:
        """
        Crawl multiple URLs in parallel.
        
        Args:
            urls: List of URLs to crawl
            wait_for_selector: Optional CSS selector to wait for
            execute_js: Optional JavaScript code to execute
            timeout: Timeout in milliseconds
            
        Returns:
            List of crawl results
        """
        try:
            config_kwargs: Dict[str, Any] = {
                "cache_mode": CacheMode.BYPASS,
                "page_timeout": timeout
            }
            if wait_for_selector:
                config_kwargs["wait_for"] = wait_for_selector
            if execute_js:
                config_kwargs["js_code"] = execute_js
                
            run_config = CrawlerRunConfig(**config_kwargs)
            
            async with AsyncWebCrawler(config=self.browser_config) as crawler:
                results = await crawler.arun_many(urls=urls, config=run_config)
                
                crawl_results = []
                for result in results:
                    if not result.success:
                        crawl_results.append({
                            "success": False,
                            "url": getattr(result, 'url', None),
                            "error": getattr(result, 'error_message', None) or "Unknown error",
                            "markdown": None,
                            "html": None,
                            "metadata": {}
                        })
                    else:
                        crawl_results.append({
                            "success": True,
                            "url": result.url,
                            "markdown": result.markdown,
                            "html": getattr(result, 'html', None),
                            "cleaned_html": getattr(result, 'cleaned_html', None),
                            "title": self._extract_title(result),
                            "metadata": {
                                "status_code": getattr(result, 'status_code', None),
                                "content_length": len(result.markdown) if result.markdown else 0
                            }
                        })
                
                return crawl_results
                
        except Exception as e:
            logger.error(f"Error crawling multiple URLs: {e}")
            return [{
                "success": False,
                "url": url,
                "error": str(e),
                "markdown": None,
                "html": None,
                "metadata": {}
            } for url in urls]
    
    def _extract_title(self, result: Any) -> Optional[str]:
        """Extract page title from crawl result."""
        if hasattr(result, 'metadata') and result.metadata:
            return result.metadata.get('title')
        return None
