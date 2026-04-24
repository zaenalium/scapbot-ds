#!/usr/bin/env python3
"""
Hugging Face Datasets integration for collecting code samples.
Supports multiple code instruction datasets.
"""

import logging
from typing import Dict, List, Optional, Tuple
from datasets import load_dataset, Dataset
import re

logger = logging.getLogger(__name__)

# Target datasets from plan.md
TARGET_DATASETS = {
    'python': [
        'iamtarun/python_code_instructions_18k_alpaca',
        'TokenBender/code_instructions_122k_alpaca_style',
    ],
    'sql': [
        'b-mc2/sql-create-context',
        'gretelai/synthetic-text-to-sql',
    ],
    'r': [
        'flytech/r-codes-and-instructions',
    ]
}

class HuggingFaceCollector:
    """Collects code samples from Hugging Face datasets."""
    
    def __init__(self, token: Optional[str] = None):
        self.token = token
        self.loaded_datasets = {}
    
    def load_dataset(self, dataset_name: str, split: str = 'train', 
                    num_samples: Optional[int] = None) -> Optional[Dataset]:
        """Load a dataset from Hugging Face."""
        try:
            logger.info(f"Loading dataset: {dataset_name}")
            
            if dataset_name in self.loaded_datasets:
                logger.info(f"Dataset {dataset_name} already loaded")
                return self.loaded_datasets[dataset_name]
            
            dataset = load_dataset(dataset_name, split=split, token=self.token)
            
            if num_samples and num_samples < len(dataset):
                dataset = dataset.select(range(num_samples))
            
            self.loaded_datasets[dataset_name] = dataset
            logger.info(f"Loaded {len(dataset)} samples from {dataset_name}")
            
            return dataset
            
        except Exception as e:
            logger.error(f"Failed to load dataset {dataset_name}: {e}")
            return None
    
    def process_alpaca_style(self, dataset: Dataset) -> List[Tuple[str, str]]:
        """Process Alpaca-style datasets (instruction/input/output format)."""
        samples = []
        
        for item in dataset:
            instruction = item.get('instruction', '')
            input_text = item.get('input', '')
            output = item.get('output', '')
            
            # Combine instruction and input
            if input_text and input_text.strip():
                full_instruction = f"{instruction} {input_text}"
            else:
                full_instruction = instruction
            
            # Validate
            if not full_instruction or not output:
                continue
            
            if len(full_instruction.split()) < 10:
                continue
            
            # Extract code from output
            code = self._extract_code(output)
            if not code:
                continue
            
            samples.append((full_instruction, code))
        
        logger.info(f"Processed {len(samples)} Alpaca-style samples")
        return samples
    
    def process_sql_create_context(self, dataset: Dataset) -> List[Tuple[str, str]]:
        """Process SQL create-context datasets."""
        samples = []
        
        for item in dataset:
            question = item.get('question', '')
            context = item.get('context', '')
            answer = item.get('answer', '')
            
            # Validate
            if not question or not answer:
                continue
            
            # Clean SQL code
            code = answer.strip()
            if not code.upper().startswith('SELECT'):
                continue
            
            # Create instruction with context
            instruction = question
            if context:
                instruction += f" Database schema: {context}"
            
            if len(instruction.split()) < 10:
                continue
            
            samples.append((instruction, code))
        
        logger.info(f"Processed {len(samples)} SQL samples")
        return samples
    
    def process_generic_code(self, dataset: Dataset) -> List[Tuple[str, str]]:
        """Process generic code instruction datasets."""
        samples = []
        
        for item in dataset:
            # Try to find instruction and code fields
            instruction = item.get('instruction') or item.get('prompt') or item.get('question')
            code = item.get('code') or item.get('response') or item.get('answer')
            
            if not instruction or not code:
                continue
            
            # Extract code if it's wrapped in markdown
            code = self._extract_code(code)
            if not code:
                continue
            
            if len(instruction.split()) < 10:
                continue
            
            samples.append((instruction, code))
        
        logger.info(f"Processed {len(samples)} generic code samples")
        return samples
    
    def _extract_code(self, text: str) -> Optional[str]:
        """Extract code from text, handling markdown fences."""
        if not text:
            return None
        
        text = text.strip()
        
        # Check for markdown code fences
        code_fence_pattern = re.compile(r'```(?:python|r|sql)?\s*\n(.*?)\n```', re.DOTALL | re.IGNORECASE)
        match = code_fence_pattern.search(text)
        
        if match:
            return match.group(1).strip()
        
        # If no code fences, return text as-is
        return text
    
    def collect_samples(self, language: str, max_samples: int = 100) -> List[Tuple[str, str]]:
        """Collect samples for a specific language."""
        all_samples = []
        
        dataset_names = TARGET_DATASETS.get(language, [])
        
        for dataset_name in dataset_names:
            logger.info(f"Processing dataset: {dataset_name}")
            
            dataset = self.load_dataset(dataset_name, num_samples=max_samples * 2)
            if not dataset:
                continue
            
            # Determine dataset type and process accordingly
            if 'alpaca' in dataset_name.lower():
                samples = self.process_alpaca_style(dataset)
            elif 'sql-create-context' in dataset_name.lower():
                samples = self.process_sql_create_context(dataset)
            elif 'synthetic-text-to-sql' in dataset_name.lower():
                samples = self.process_sql_create_context(dataset)
            else:
                samples = self.process_generic_code(dataset)
            
            all_samples.extend(samples)
            
            if len(all_samples) >= max_samples:
                break
        
        return all_samples[:max_samples]
    
    def collect_all_samples(self, max_per_language: int = 100) -> Dict[str, List[Tuple[str, str]]]:
        """Collect samples for all target languages."""
        results = {}
        
        for language in TARGET_DATASETS.keys():
            results[language] = self.collect_samples(language, max_per_language)
        
        total = sum(len(samples) for samples in results.values())
        logger.info(f"Total samples collected: {total}")
        
        return results
    
    def categorize_sample(self, instruction: str, code: str, language_hint: str = None) -> str:
        """Categorize a sample into the appropriate bucket."""
        code_lower = code.lower()
        
        # Use language hint if provided
        if language_hint:
            lang = language_hint.lower()
        else:
            # Infer from code
            if 'import polars' in code_lower or 'pl\.' in code_lower:
                lang = 'python'
            elif 'import pandas' in code_lower:
                lang = 'python'
            elif 'library(polars)' in code_lower or 'pl\$' in code_lower:
                lang = 'r'
            elif 'library(' in code_lower or 'dplyr' in code_lower:
                lang = 'r'
            elif 'SELECT' in code.upper():
                lang = 'sql'
            else:
                lang = 'unknown'
        
        # Determine bucket
        if lang == 'python':
            if 'import polars' in code_lower or 'pl\.' in code_lower:
                return 'python_polars'
            elif 'import pandas' in code_lower:
                return 'python_pandas'
            else:
                return 'python_other'
        elif lang == 'r':
            if 'library(polars)' in code_lower or 'pl\$' in code_lower:
                return 'r_polars'
            else:
                return 'r_tidyverse'
        elif lang == 'sql':
            code_upper = code.upper()
            if 'BIGQUERY' in code_upper or '`' in code or 'UNNEST' in code_upper:
                return 'sql_bigquery'
            else:
                return 'sql_postgresql'
        
        return 'python_other'  # Default

def main():
    """Test Hugging Face collector."""
    import os
    from dotenv import load_dotenv
    
    load_dotenv()
    token = os.getenv('HF_TOKEN')
    
    collector = HuggingFaceCollector(token=token)
    
    # Test loading a few samples from each category
    print("Testing Python datasets...")
    python_samples = collector.collect_samples('python', max_samples=5)
    print(f"Collected {len(python_samples)} Python samples")
    
    print("\nTesting SQL datasets...")
    sql_samples = collector.collect_samples('sql', max_samples=5)
    print(f"Collected {len(sql_samples)} SQL samples")
    
    print("\nTesting R datasets...")
    r_samples = collector.collect_samples('r', max_samples=5)
    print(f"Collected {len(r_samples)} R samples")
    
    # Show sample
    if python_samples:
        instruction, code = python_samples[0]
        print(f"\nSample instruction: {instruction[:150]}...")
        print(f"Sample code length: {len(code)} chars")

if __name__ == '__main__':
    main()
