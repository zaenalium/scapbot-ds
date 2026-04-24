#!/usr/bin/env python3
"""
Polars documentation scraper for collecting code examples.
Supports both Python and R Polars documentation.
"""

import requests
import logging
from typing import Dict, List, Optional, Tuple
from bs4 import BeautifulSoup
import re
from urllib.parse import urljoin, urlparse
import time

logger = logging.getLogger(__name__)

POLARS_DOCS_BASE = {
    'python': 'https://docs.pola.rs/api/python/stable/reference/',
    'r': 'https://rpolars.github.io/reference/'
}

class PolarsDocsScraper:
    """Scrapes code examples from Polars documentation."""
    
    def __init__(self, rate_limit: float = 1.0):
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (compatible; CodeCollector/1.0)'
        })
        self.rate_limit = rate_limit
        self.last_request_time = 0
    
    def _rate_limit(self):
        """Apply rate limiting."""
        current_time = time.time()
        time_since_last = current_time - self.last_request_time
        if time_since_last < self.rate_limit:
            sleep_time = self.rate_limit - time_since_last
            time.sleep(sleep_time)
        self.last_request_time = time.time()
    
    def get_page(self, url: str) -> Optional[BeautifulSoup]:
        """Get and parse a page."""
        self._rate_limit()
        
        try:
            response = self.session.get(url, timeout=30)
            if response.status_code != 200:
                logger.error(f"Failed to fetch {url}: {response.status_code}")
                return None
            
            return BeautifulSoup(response.text, 'html.parser')
            
        except Exception as e:
            logger.error(f"Error fetching {url}: {e}")
            return None
    
    def scrape_python_docs(self, max_functions: int = 50) -> List[Tuple[str, str]]:
        """Scrape Python Polars documentation."""
        samples = []
        
        base_url = POLARS_DOCS_BASE['python']
        logger.info(f"Scraping Python Polars docs from {base_url}")
        
        # Get the reference page
        page = self.get_page(base_url)
        if not page:
            logger.error("Failed to load Python Polars reference page")
            return samples
        
        # Find all function/class links
        links = page.find_all('a', href=True)
        
        processed_count = 0
        for link in links:
            if processed_count >= max_functions:
                break
            
            href = link['href']
            text = link.get_text().strip()
            
            # Skip non-function links
            if not href or href.startswith('#') or href.startswith('http'):
                continue
            
            # Skip navigation links
            if text in ['Index', 'Module Index', 'Search Page']:
                continue
            
            # Build full URL
            function_url = urljoin(base_url, href)
            
            # Scrape function page
            function_samples = self._scrape_python_function(function_url, text)
            samples.extend(function_samples)
            
            if function_samples:
                processed_count += 1
        
        logger.info(f"Scraped {len(samples)} samples from Python Polars docs")
        return samples
    
    def _scrape_python_function(self, url: str, function_name: str) -> List[Tuple[str, str]]:
        """Scrape a single Python function documentation page."""
        samples = []
        
        page = self.get_page(url)
        if not page:
            return samples
        
        # Find the description
        description_elem = page.find(class_='rubric', string='Description')
        description = ''
        if description_elem:
            # Get text after the description header
            next_elem = description_elem.find_next_sibling()
            if next_elem:
                description = next_elem.get_text(strip=True)
        
        # Find examples section
        examples_elem = page.find(class_='rubric', string='Examples')
        if not examples_elem:
            return samples
        
        # Get code blocks after examples
        code_blocks = []
        next_elem = examples_elem.find_next_sibling()
        
        while next_elem and next_elem.name != 'section':
            if next_elem.name == 'div' and 'highlight' in next_elem.get('class', []):
                code_elem = next_elem.find('code')
                if code_elem:
                    code_text = code_elem.get_text()
                    code_blocks.append(code_text)
            next_elem = next_elem.find_next_sibling()
        
        # Process code blocks
        for code in code_blocks:
            # Clean code
            code = code.strip()
            
            # Check length
            code_lines = [l for l in code.split('\n') if l.strip()]
            if len(code_lines) < 10 or len(code_lines) > 150:
                continue
            
            # Check for import
            if not code.startswith('import ') and 'import ' not in code[:200]:
                continue
            
            # Generate instruction
            instruction = self._generate_python_instruction(function_name, description, code)
            
            samples.append((instruction, code))
        
        return samples
    
    def _generate_python_instruction(self, function_name: str, description: str, code: str) -> str:
        """Generate instruction for Python Polars code."""
        # Extract what the code does
        action = description.lower() if description else "perform data operations"
        
        if len(action.split()) < 10:
            action = f"use {function_name} to {action} with polars lazyframe and method chaining"
        
        instruction = f"Using the Polars Python library, {action}. Include imports and example usage."
        
        return instruction
    
    def scrape_r_docs(self, max_functions: int = 50) -> List[Tuple[str, str]]:
        """Scrape R Polars documentation."""
        samples = []
        
        base_url = POLARS_DOCS_BASE['r']
        logger.info(f"Scraping R Polars docs from {base_url}")
        
        # Get the reference page
        page = self.get_page(base_url)
        if not page:
            logger.error("Failed to load R Polars reference page")
            return samples
        
        # Find all function links
        links = page.find_all('a', href=True)
        
        processed_count = 0
        for link in links:
            if processed_count >= max_functions:
                break
            
            href = link['href']
            text = link.get_text().strip()
            
            # Skip non-function links
            if not href or href.startswith('#') or href.startswith('http'):
                continue
            
            # Build full URL
            function_url = urljoin(base_url, href)
            
            # Scrape function page
            function_samples = self._scrape_r_function(function_url, text)
            samples.extend(function_samples)
            
            if function_samples:
                processed_count += 1
        
        logger.info(f"Scraped {len(samples)} samples from R Polars docs")
        return samples
    
    def _scrape_r_function(self, url: str, function_name: str) -> List[Tuple[str, str]]:
        """Scrape a single R function documentation page."""
        samples = []
        
        page = self.get_page(url)
        if not page:
            return samples
        
        # Find examples section (typically under "Examples" heading)
        headings = page.find_all(re.compile(r'^h[1-6]$'), string=re.compile(r'Examples?', re.IGNORECASE))
        
        for heading in headings:
            # Get code blocks after examples
            code_blocks = []
            next_elem = heading.find_next_sibling()
            
            while next_elem and next_elem.name not in ['h1', 'h2', 'h3', 'h4', 'h5', 'h6']:
                if next_elem.name == 'pre':
                    code_elem = next_elem.find('code')
                    if code_elem:
                        code_text = code_elem.get_text()
                        code_blocks.append(code_text)
                next_elem = next_elem.find_next_sibling()
            
            # Process code blocks
            for code in code_blocks:
                # Clean code
                code = code.strip()
                
                # Check length
                code_lines = [l for l in code.split('\n') if l.strip()]
                if len(code_lines) < 10 or len(code_lines) > 150:
                    continue
                
                # Check for library() or require()
                if not code.startswith('library(') and not code.startswith('require('):
                    continue
                
                # Generate instruction
                instruction = self._generate_r_instruction(function_name, code)
                
                samples.append((instruction, code))
        
        return samples
    
    def _generate_r_instruction(self, function_name: str, code: str) -> str:
        """Generate instruction for R Polars code."""
        # Extract what the code does
        instruction = f"Using the R polars package (pl$DataFrame or pl$LazyFrame), write code that uses {function_name} for data manipulation. Include library() calls and method chaining with $ syntax."
        
        return instruction
    
    def scrape_all(self, max_per_language: int = 50) -> Dict[str, List[Tuple[str, str]]]:
        """Scrape both Python and R documentation."""
        results = {}
        
        results['python'] = self.scrape_python_docs(max_per_language)
        results['r'] = self.scrape_r_docs(max_per_language)
        
        return results
    
    def close(self):
        """Close session."""
        self.session.close()

def main():
    """Test Polars documentation scraper."""
    scraper = PolarsDocsScraper(rate_limit=1.0)
    
    print("Scraping Python Polars documentation...")
    python_samples = scraper.scrape_python_docs(max_functions=5)
    print(f"Collected {len(python_samples)} Python samples")
    
    if python_samples:
        instruction, code = python_samples[0]
        print(f"\nSample instruction: {instruction[:150]}...")
        print(f"Sample code preview: {code[:200]}...")
    
    print("\nScraping R Polars documentation...")
    r_samples = scraper.scrape_r_docs(max_functions=5)
    print(f"Collected {len(r_samples)} R samples")
    
    scraper.close()

if __name__ == '__main__':
    main()
