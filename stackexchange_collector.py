#!/usr/bin/env python3
"""
Stack Exchange API integration for collecting code samples from Stack Overflow.
Fetches accepted answers with high scores for specific tags.
"""

import requests
import time
import logging
from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass
import re

logger = logging.getLogger(__name__)

@dataclass
class StackOverflowQuestion:
    """Question information."""
    question_id: int
    title: str
    body: str
    tags: List[str]
    score: int
    view_count: int
    answer_count: int
    creation_date: int

@dataclass
class StackOverflowAnswer:
    """Answer information."""
    answer_id: int
    question_id: int
    body: str
    score: int
    is_accepted: bool
    owner_name: str
    owner_reputation: int

class StackExchangeCollector:
    """Collects code samples from Stack Overflow."""
    
    BASE_URL = "https://api.stackexchange.com/2.3"
    
    def __init__(self, key: Optional[str] = None, access_token: Optional[str] = None):
        self.key = key
        self.access_token = access_token
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Code-Collector-Agent/1.0'
        })
        
        self.rate_limit_remaining = 300
        self.rate_limit_reset = time.time()
    
    def check_rate_limit(self) -> bool:
        """Check and handle rate limits."""
        if self.rate_limit_remaining < 10:
            wait_time = self.rate_limit_reset - time.time()
            if wait_time > 0:
                logger.warning(f"Rate limit reached. Waiting {wait_time:.0f}s")
                time.sleep(wait_time)
        
        response = self.session.get(f"{self.BASE_URL}/info?site=stackoverflow")
        if response.status_code == 200:
            data = response.json()
            quota = data.get('quota_remaining', 0)
            self.rate_limit_remaining = quota
            logger.debug(f"Rate limit: {quota} remaining")
        
        return True
    
    def search_questions(self, tags: List[str], min_score: int = 0, 
                       max_results: int = 100) -> List[StackOverflowQuestion]:
        """Search for questions with specific tags."""
        self.check_rate_limit()
        
        # Build parameters
        params = {
            'order': 'desc',
            'sort': 'votes',
            'tagged': ';'.join(tags),
            'min': min_score,
            'pagesize': min(max_results, 100),
            'site': 'stackoverflow',
            'filter': 'withbody'
        }
        
        if self.key:
            params['key'] = self.key
        if self.access_token:
            params['access_token'] = self.access_token
        
        questions = []
        response = self.session.get(f"{self.BASE_URL}/questions", params=params)
        
        if response.status_code != 200:
            logger.error(f"Stack Overflow search failed: {response.status_code} - {response.text}")
            return questions
        
        data = response.json()
        for item in data.get('items', []):
            question = StackOverflowQuestion(
                question_id=item['question_id'],
                title=item['title'],
                body=item.get('body', ''),
                tags=item.get('tags', []),
                score=item.get('score', 0),
                view_count=item.get('view_count', 0),
                answer_count=item.get('answer_count', 0),
                creation_date=item.get('creation_date', 0)
            )
            questions.append(question)
        
        logger.info(f"Found {len(questions)} questions with tags {tags}")
        return questions
    
    def get_accepted_answers(self, question_ids: List[int], 
                           min_answer_score: int = 3) -> List[StackOverflowAnswer]:
        """Get accepted answers for a list of questions."""
        self.check_rate_limit()
        
        params = {
            'order': 'desc',
            'sort': 'votes',
            'site': 'stackoverflow',
            'filter': 'withbody',
            'pagesize': 100
        }
        
        if self.key:
            params['key'] = self.key
        if self.access_token:
            params['access_token'] = self.access_token
        
        answers = []
        
        for qid in question_ids:
            response = self.session.get(f"{self.BASE_URL}/questions/{qid}/answers", params=params)
            
            if response.status_code != 200:
                logger.error(f"Failed to get answers for question {qid}: {response.status_code}")
                continue
            
            data = response.json()
            for item in data.get('items', []):
                # Check if accepted and meets score threshold
                if item.get('is_accepted', False) and item.get('score', 0) >= min_answer_score:
                    answer = StackOverflowAnswer(
                        answer_id=item['answer_id'],
                        question_id=qid,
                        body=item.get('body', ''),
                        score=item.get('score', 0),
                        is_accepted=item.get('is_accepted', False),
                        owner_name=item.get('owner', {}).get('display_name', 'Unknown'),
                        owner_reputation=item.get('owner', {}).get('reputation', 0)
                    )
                    answers.append(answer)
        
        logger.info(f"Found {len(answers)} accepted answers")
        return answers
    
    def extract_code_from_html(self, html: str) -> Optional[str]:
        """Extract code from HTML content."""
        # Find code blocks in <pre><code> tags
        code_pattern = re.compile(r'<pre><code>(.*?)</code></pre>', re.DOTALL)
        matches = code_pattern.findall(html)
        
        if not matches:
            return None
        
        # Extract first code block and clean it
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
    
    def clean_text(self, html: str) -> str:
        """Clean HTML to plain text."""
        from bs4 import BeautifulSoup
        soup = BeautifulSoup(html, 'html.parser')
        return soup.get_text(separator=' ', strip=True)
    
    def collect_code_samples(self, tags: List[str], min_question_score: int = 1,
                           min_answer_score: int = 3, max_results: int = 50) -> List[Tuple[str, str]]:
        """Collect code samples from Stack Overflow."""
        samples = []
        
        # Search for questions
        questions = self.search_questions(tags, min_question_score, max_results)
        
        # Get accepted answers
        question_ids = [q.question_id for q in questions]
        answers = self.get_accepted_answers(question_ids, min_answer_score)
        
        # Extract code from answers
        for answer in answers:
            # Extract code
            code = self.extract_code_from_html(answer.body)
            
            if not code:
                continue
            
            # Check length
            code_lines = [l for l in code.split('\n') if l.strip() and 
                        not l.strip().startswith('#') and not l.strip().startswith('//')]
            if len(code_lines) < 10 or len(code_lines) > 150:
                continue
            
            # Get question for instruction
            question = next((q for q in questions if q.question_id == answer.question_id), None)
            if not question:
                continue
            
            # Generate instruction from question title and body
            instruction = self._generate_instruction(question, tags)
            
            samples.append((instruction, code))
        
        logger.info(f"Collected {len(samples)} code samples from Stack Overflow")
        return samples
    
    def _generate_instruction(self, question: StackOverflowQuestion, tags: List[str]) -> str:
        """Generate instruction from question."""
        # Clean question body
        question_text = self.clean_text(question.body)
        
        # Try to create instruction from title
        instruction = question.title
        
        # Add relevant details from body (first 100 chars)
        if question_text and len(question_text) < 100:
            instruction += f" {question_text}"
        
        # Add language context from tags
        language = 'Python' if 'python' in tags else 'SQL' if 'sql' in tags or 'postgresql' in tags else 'code'
        if 'r' in tags and 'python' not in tags:
            language = 'R'
        
        # Ensure instruction is complete
        if len(instruction.split()) < 10:
            instruction = f"Write {language} code that {instruction.lower()}. Include all necessary imports and example usage."
        
        return instruction
    
    def close(self):
        """Close session."""
        self.session.close()

def main():
    """Test Stack Exchange collector."""
    import os
    from dotenv import load_dotenv
    
    load_dotenv()
    key = os.getenv('STACK_EXCHANGE_KEY')
    
    collector = StackExchangeCollector(key=key)
    
    # Collect Python Polars samples
    print("Collecting Python Polars samples...")
    samples = collector.collect_code_samples(
        tags=['python', 'polars'],
        min_question_score=1,
        min_answer_score=3,
        max_results=10
    )
    
    print(f"\nFound {len(samples)} samples")
    
    for i, (instruction, code) in enumerate(samples[:3]):
        print(f"\nSample {i+1}:")
        print(f"Instruction: {instruction[:150]}...")
        print(f"Code length: {len(code)} chars")
        print(f"Code preview: {code[:200]}...")
    
    collector.close()

if __name__ == '__main__':
    main()
