#!/usr/bin/env python3
"""
GitHub API integration for collecting code samples from repositories.
Filters by license, stars, and extracts code from specific file types.
"""

import requests
import time
import logging
from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass
import re

logger = logging.getLogger(__name__)

ACCEPTED_LICENSES = ['mit', 'apache-2.0', 'bsd-2-clause', 'bsd-3-clause']
MIN_STARS = 10
TARGET_EXTENSIONS = {
    'python': ['.py'],
    'r': ['.R'],
    'sql': ['.sql']
}

@dataclass
class GitHubRepo:
    """Repository information."""
    name: str
    full_name: str
    url: str
    stars: int
    language: str
    license: Optional[str]
    description: str

@dataclass
class GitHubFile:
    """File information."""
    name: str
    path: str
    url: str
    raw_url: str
    size: int
    language: str

class GitHubCollector:
    """Collects code samples from GitHub."""
    
    def __init__(self, token: Optional[str] = None):
        self.token = token
        self.session = requests.Session()
        self.session.headers.update({
            'Accept': 'application/vnd.github.v3+json',
            'User-Agent': 'Code-Collector-Agent/1.0'
        })
        if token:
            self.session.headers.update({
                'Authorization': f'token {token}'
            })
        
        self.rate_limit_remaining = 5000
        self.rate_limit_reset = time.time() + 3600
    
    def check_rate_limit(self) -> bool:
        """Check and handle rate limits."""
        if self.rate_limit_remaining < 10:
            wait_time = self.rate_limit_reset - time.time()
            if wait_time > 0:
                logger.warning(f"Rate limit reached. Waiting {wait_time:.0f}s")
                time.sleep(wait_time)
        
        response = self.session.get('https://api.github.com/rate_limit')
        if response.status_code == 200:
            data = response.json()
            core = data.get('resources', {}).get('core', {})
            self.rate_limit_remaining = core.get('remaining', 0)
            self.rate_limit_reset = core.get('reset', time.time() + 3600)
            logger.debug(f"Rate limit: {self.rate_limit_remaining} remaining")
        
        return True
    
    def search_repositories(self, query: str, language: str, max_results: int = 10) -> List[GitHubRepo]:
        """Search GitHub for repositories matching criteria."""
        self.check_rate_limit()
        
        # Build query with filters
        full_query = f"{query} language:{language} stars:>={MIN_STARS}"
        params = {
            'q': full_query,
            'sort': 'stars',
            'order': 'desc',
            'per_page': min(max_results, 100),
            'page': 1
        }
        
        repos = []
        response = self.session.get('https://api.github.com/search/repositories', params=params)
        
        if response.status_code != 200:
            logger.error(f"GitHub search failed: {response.status_code} - {response.text}")
            return repos
        
        data = response.json()
        for item in data.get('items', []):
            license_info = item.get('license', {}).get('spdx_id', '').lower()
            
            # Check license
            if license_info not in ACCEPTED_LICENSES:
                logger.debug(f"Skipping {item['full_name']}: license {license_info} not accepted")
                continue
            
            repo = GitHubRepo(
                name=item['name'],
                full_name=item['full_name'],
                url=item['html_url'],
                stars=item['stargazers_count'],
                language=item.get('language', '').lower(),
                license=license_info,
                description=item.get('description', '')
            )
            repos.append(repo)
        
        logger.info(f"Found {len(repos)} repositories matching criteria")
        return repos
    
    def get_repository_files(self, repo: GitHubRepo, language: str, max_files: int = 50) -> List[GitHubFile]:
        """Get list of code files from repository."""
        self.check_rate_limit()
        
        extensions = TARGET_EXTENSIONS.get(language.lower(), TARGET_EXTENSIONS['python'])
        files = []
        
        # Get repository contents (root level)
        response = self.session.get(f"https://api.github.com/repos/{repo.full_name}/contents/")
        
        if response.status_code != 200:
            logger.error(f"Failed to list files for {repo.full_name}: {response.status_code}")
            return files
        
        items = response.json()
        
        # Recursively get files
        files = self._get_files_recursive(repo.full_name, items, extensions, max_files)
        
        logger.info(f"Found {len(files)} {language} files in {repo.full_name}")
        return files
    
    def _get_files_recursive(self, repo_full_name: str, items: List[Dict], 
                           extensions: List[str], max_files: int, path: str = "") -> List[GitHubFile]:
        """Recursively get files from repository structure."""
        files = []
        
        for item in items[:max_files]:  # Limit to prevent infinite loops
            item_path = f"{path}/{item['name']}" if path else item['name']
            
            if item['type'] == 'file':
                # Check extension
                if any(item['name'].endswith(ext) for ext in extensions):
                    file_info = GitHubFile(
                        name=item['name'],
                        path=item_path,
                        url=item['url'],
                        raw_url=item['download_url'],
                        size=item.get('size', 0),
                        language=self._detect_language(item['name'])
                    )
                    files.append(file_info)
            
            elif item['type'] == 'dir':
                # Skip common non-code directories
                if item['name'] in ['.git', '__pycache__', 'node_modules', 'venv', '.venv']:
                    continue
                
                # Recursively get files from subdirectory
                self.check_rate_limit()
                response = self.session.get(item['url'])
                
                if response.status_code == 200:
                    sub_items = response.json()
                    sub_files = self._get_files_recursive(repo_full_name, sub_items, 
                                                        extensions, max_files, item_path)
                    files.extend(sub_files)
        
        return files
    
    def get_file_content(self, file: GitHubFile) -> Optional[str]:
        """Get raw content of a file."""
        self.check_rate_limit()
        
        response = self.session.get(file.raw_url)
        
        if response.status_code != 200:
            logger.error(f"Failed to get content for {file.path}: {response.status_code}")
            return None
        
        return response.text
    
    def extract_code_samples(self, repo: GitHubRepo, language: str, 
                           max_files: int = 20) -> List[Tuple[str, str]]:
        """Extract code samples from a repository."""
        samples = []
        
        # Get files
        files = self.get_repository_files(repo, language, max_files)
        
        for file in files[:max_files]:
            # Get file content
            content = self.get_file_content(file)
            
            if not content:
                continue
            
            # Check length (skip very small or very large files)
            lines = [l for l in content.split('\n') if l.strip() and not l.strip().startswith('#')]
            if len(lines) < 10 or len(lines) > 150:
                continue
            
            # Extract instruction from docstring or function name
            instruction = self._generate_instruction(content, file.name, language)
            
            samples.append((instruction, content))
        
        logger.info(f"Extracted {len(samples)} samples from {repo.full_name}")
        return samples
    
    def _generate_instruction(self, code: str, filename: str, language: str) -> str:
        """Generate instruction from code content."""
        # Try to extract docstring
        docstring_match = re.search(r'"""(.*?)"""', code, re.DOTALL)
        if docstring_match:
            docstring = docstring_match.group(1).strip()
            if len(docstring.split()) >= 10:
                return f"Write a {language} script that {docstring.lower()}"
        
        # Try to extract function name and infer purpose
        func_match = re.search(r'def\s+(\w+)\s*\(', code)
        if func_match:
            func_name = func_match.group(1)
            purpose = self._infer_purpose(func_name)
            return f"Write a {language} function that {purpose}"
        
        # Fallback
        return f"Write a {language} script that performs data analysis and processing operations on {filename}"
    
    def _infer_purpose(self, func_name: str) -> str:
        """Infer purpose from function name."""
        name_lower = func_name.lower()
        
        if 'analyze' in name_lower:
            return "analyzes and processes data to extract insights"
        elif 'transform' in name_lower or 'process' in name_lower:
            return "transforms and processes input data"
        elif 'calculate' in name_lower or 'compute' in name_lower:
            return "calculates and computes metrics from data"
        elif 'filter' in name_lower:
            return "filters and selects relevant data"
        elif 'aggregate' in name_lower or 'summarize' in name_lower:
            return "aggregates and summarizes data"
        elif 'visualize' in name_lower or 'plot' in name_lower:
            return "creates visualizations and plots"
        elif 'clean' in name_lower or 'preprocess' in name_lower:
            return "cleans and preprocesses raw data"
        elif 'train' in name_lower or 'fit' in name_lower:
            return "trains a machine learning model"
        elif 'predict' in name_lower:
            return "makes predictions using a trained model"
        elif 'load' in name_lower or 'read' in name_lower:
            return "loads and reads data from various sources"
        else:
            return "processes and manipulates data efficiently"
    
    def _detect_language(self, filename: str) -> str:
        """Detect programming language from filename."""
        if filename.endswith('.py'):
            return 'python'
        elif filename.endswith('.R'):
            return 'r'
        elif filename.endswith('.sql'):
            return 'sql'
        else:
            return 'unknown'
    
    def close(self):
        """Close session."""
        self.session.close()

def main():
    """Test GitHub collector."""
    import os
    from dotenv import load_dotenv
    
    load_dotenv()
    token = os.getenv('GITHUB_TOKEN')
    
    collector = GitHubCollector(token)
    
    # Search for Python Polars repositories
    repos = collector.search_repositories('polars dataframe', 'python', max_results=5)
    print(f"Found {len(repos)} repositories")
    
    for repo in repos[:2]:  # Test with first 2 repos
        print(f"\nProcessing {repo.full_name}...")
        samples = collector.extract_code_samples(repo, 'python', max_files=5)
        print(f"Extracted {len(samples)} samples")
        
        for i, (instruction, code) in enumerate(samples[:2]):
            print(f"\nSample {i+1}:")
            print(f"Instruction: {instruction[:100]}...")
            print(f"Code length: {len(code)} chars")
    
    collector.close()

if __name__ == '__main__':
    main()
