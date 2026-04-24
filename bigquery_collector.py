#!/usr/bin/env python3
"""
BigQuery Public Datasets integration for collecting code samples.
Queries public GitHub repositories and Stack Overflow datasets.
"""

import logging
from typing import Dict, List, Optional, Tuple
import base64
import re

logger = logging.getLogger(__name__)

try:
    from google.cloud import bigquery
    BQ_AVAILABLE = True
except ImportError:
    BQ_AVAILABLE = False
    logger.warning("google-cloud-bigquery not installed. BigQuery integration disabled.")

class BigQueryPublicCollector:
    """Collects code samples from BigQuery public datasets."""
    
    PUBLIC_PROJECTS = {
        'github_repos': 'bigquery-public-data.github_repos',
        'stackoverflow': 'bigquery-public-data.stackoverflow'
    }
    
    def __init__(self, project_id: Optional[str] = None):
        if not BQ_AVAILABLE:
            raise ImportError("google-cloud-bigquery not installed")
        
        self.client = bigquery.Client(project=project_id) if project_id else bigquery.Client()
        self.job_config = bigquery.QueryJobConfig()
    
    def collect_github_code(self, language: str, max_repos: int = 50, 
                           max_files_per_repo: int = 20) -> List[Tuple[str, str]]:
        """Collect Python/R/SQL code from GitHub repositories."""
        samples = []
        
        if language.lower() == 'python':
            extension = '.py'
            table = f"{self.PUBLIC_PROJECTS['github_repos']}.sample_files"
        elif language.lower() == 'r':
            extension = '.R'
            table = f"{self.PUBLIC_PROJECTS['github_repos']}.sample_files"
        elif language.lower() == 'sql':
            extension = '.sql'
            table = f"{self.PUBLIC_PROJECTS['github_repos']}.sample_files"
        else:
            logger.error(f"Unsupported language: {language}")
            return samples
        
        logger.info(f"Querying BigQuery public GitHub data for {language}")
        
        # Query for code files
        query = f"""
        SELECT 
            repo_name,
            path,
            content,
            size
        FROM `{table}`
        WHERE 
            path LIKE '%{extension}'
            AND size > 1000
            AND size < 10000
        ORDER BY RAND()
        LIMIT {max_repos * max_files_per_repo}
        """
        
        try:
            results = self.client.query(query).result()
            
            for row in results:
                # Decode content
                try:
                    code = base64.b64decode(row['content']).decode('utf-8', errors='ignore')
                except Exception as e:
                    logger.debug(f"Failed to decode content: {e}")
                    continue
                
                # Check length
                code_lines = [l for l in code.split('\n') if l.strip() and 
                            not l.strip().startswith('#') and not l.strip().startswith('//')]
                if len(code_lines) < 10 or len(code_lines) > 150:
                    continue
                
                # Generate instruction
                filename = row['path'].split('/')[-1]
                instruction = self._generate_github_instruction(code, filename, language)
                
                samples.append((instruction, code))
                
                if len(samples) >= max_repos:
                    break
            
            logger.info(f"Collected {len(samples)} samples from GitHub public data")
            
        except Exception as e:
            logger.error(f"Error querying GitHub public data: {e}")
        
        return samples
    
    def collect_stackoverflow_code(self, language: str, max_questions: int = 100) -> List[Tuple[str, str]]:
        """Collect code from Stack Overflow public dataset."""
        samples = []
        
        if language.lower() == 'sql':
            table_posts = f"{self.PUBLIC_PROJECTS['stackoverflow']}.posts_questions"
            table_answers = f"{self.PUBLIC_PROJECTS['stackoverflow']}.posts_answers"
        else:
            logger.error(f"Unsupported language for Stack Overflow: {language}")
            return samples
        
        logger.info(f"Querying BigQuery public Stack Overflow data")
        
        # Query for accepted SQL answers
        query = f"""
        WITH accepted_answers AS (
            SELECT 
                a.id AS answer_id,
                a.body AS answer_body,
                a.score AS answer_score,
                q.id AS question_id,
                q.title AS question_title,
                q.body AS question_body,
                q.tags AS question_tags,
                q.view_count,
                q.answer_count
            FROM `{table_answers}` a
            JOIN `{table_posts}` q ON a.parent_id = q.id
            WHERE a.accepted_answer_id IS NOT NULL
                AND a.score >= 3
                AND CONTAINS_SUBSTR(ARRAY_TO_STRING(q.tags, ','), 'sql')
            ORDER BY a.score DESC
            LIMIT {max_questions * 2}
        )
        SELECT 
            question_id,
            question_title,
            question_body,
            answer_body,
            answer_score
        FROM accepted_answers
        WHERE answer_score >= 3
        LIMIT {max_questions}
        """
        
        try:
            results = self.client.query(query).result()
            
            for row in results:
                # Extract code from HTML
                code = self._extract_code_from_html(row['answer_body'])
                
                if not code:
                    continue
                
                # Clean SQL
                code = re.sub(r'```sql\s*', '', code)
                code = re.sub(r'```\s*', '', code)
                code = code.strip()
                
                # Check length
                code_lines = [l for l in code.split('\n') if l.strip()]
                if len(code_lines) < 10 or len(code_lines) > 150:
                    continue
                
                # Generate instruction
                question_text = self._clean_html(row['question_body'])
                instruction = f"Write a SQL query that {row['question_title'].lower()}"
                if question_text:
                    instruction += f" Context: {question_text[:200]}"
                
                samples.append((instruction, code))
                
                if len(samples) >= max_questions:
                    break
            
            logger.info(f"Collected {len(samples)} samples from Stack Overflow public data")
            
        except Exception as e:
            logger.error(f"Error querying Stack Overflow public data: {e}")
        
        return samples
    
    def _extract_code_from_html(self, html: str) -> Optional[str]:
        """Extract code from HTML content."""
        # Find code blocks in <pre><code> tags
        code_pattern = re.compile(r'<pre><code>(.*?)</code></pre>', re.DOTALL)
        matches = code_pattern.findall(html)
        
        if not matches:
            return None
        
        # Extract first code block
        code = matches[0]
        
        # Remove HTML entities and tags
        code = re.sub(r'&lt;', '<', code)
        code = re.sub(r'&gt;', '>', code)
        code = re.sub(r'&amp;', '&', code)
        code = re.sub(r'<[^>]+>', '', code)
        
        # Decode HTML entities
        import html
        code = html.unescape(code)
        
        return code.strip()
    
    def _clean_html(self, html: str) -> str:
        """Clean HTML to plain text."""
        from bs4 import BeautifulSoup
        soup = BeautifulSoup(html, 'html.parser')
        return soup.get_text(separator=' ', strip=True)
    
    def _generate_github_instruction(self, code: str, filename: str, language: str) -> str:
        """Generate instruction from GitHub code."""
        # Try to extract docstring
        docstring_match = re.search(r'"""(.*?)"""', code, re.DOTALL)
        if docstring_match:
            docstring = docstring_match.group(1).strip()
            if len(docstring.split()) >= 10:
                return f"Write a {language} script that {docstring.lower()}"
        
        # Try to extract function name
        func_match = re.search(r'def\s+(\w+)\s*\(', code)
        if func_match:
            func_name = func_match.group(1)
            purpose = self._infer_purpose(func_name)
            return f"Write a {language} function that {purpose}"
        
        # Fallback
        return f"Write a {language} script for data processing in {filename}"
    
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
        else:
            return "processes and manipulates data efficiently"
    
    def close(self):
        """Close client."""
        self.client.close()

def main():
    """Test BigQuery public collector."""
    try:
        import os
        from dotenv import load_dotenv
        
        load_dotenv()
        project_id = os.getenv('GCP_PROJECT_ID')
        
        collector = BigQueryPublicCollector(project_id=project_id)
        
        print("Testing GitHub public dataset...")
        python_samples = collector.collect_github_code('python', max_repos=5)
        print(f"Collected {len(python_samples)} Python samples")
        
        print("\nTesting Stack Overflow public dataset...")
        sql_samples = collector.collect_stackoverflow_code('sql', max_questions=5)
        print(f"Collected {len(sql_samples)} SQL samples")
        
        collector.close()
        
    except ImportError as e:
        print(f"BigQuery not available: {e}")
        print("Install with: pip install google-cloud-bigquery")

if __name__ == '__main__':
    main()
