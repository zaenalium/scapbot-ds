#!/usr/bin/env python3
"""
Code Dataset Collection Agent for Qwen 2.5 Coder 3B fine-tuning.
Collects high-quality code samples in JSONL format for Python, R, SQL (PostgreSQL and BigQuery).
"""

import json
import hashlib
import ast
import re
import os
import sys
import time
import random
import subprocess
from datetime import datetime
from typing import Dict, List, Optional, Tuple, Any
from dataclasses import dataclass, asdict
from pathlib import Path
import logging

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('dataset/collection_log.json'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# System prompt as specified in plan.md
SYSTEM_PROMPT = "You are a data science coding assistant. Provide complete, runnable code with imports, inline comments, and example usage. Do not truncate the code."

# Target buckets with their labels and targets
BUCKETS = {
    'python_pandas': {'label': 'Python – pandas', 'target_pct': 20, 'target_n': 2000},
    'python_polars': {'label': 'Python – polars', 'target_pct': 15, 'target_n': 1500},
    'python_other': {'label': 'Python – other', 'target_pct': 5, 'target_n': 500},
    'r_tidyverse': {'label': 'R – tidyverse/base', 'target_pct': 10, 'target_n': 1000},
    'r_polars': {'label': 'R – polars', 'target_pct': 5, 'target_n': 500},
    'sql_postgresql': {'label': 'SQL – PostgreSQL', 'target_pct': 25, 'target_n': 2500},
    'sql_bigquery': {'label': 'SQL – BigQuery', 'target_pct': 20, 'target_n': 2000},
}

TOTAL_TARGET = 10000

@dataclass
class CollectionStats:
    """Track collection statistics."""
    total_samples: int = 0
    per_bucket: Dict[str, int] = None
    sources_used: List[str] = None
    errors_encountered: List[str] = None
    dedup_count: int = 0
    start_time: str = None
    
    def __post_init__(self):
        if self.per_bucket is None:
            self.per_bucket = {bucket: 0 for bucket in BUCKETS}
        if self.sources_used is None:
            self.sources_used = []
        if self.errors_encountered is None:
            self.errors_encountered = []
        if self.start_time is None:
            self.start_time = datetime.now().isoformat()

class CodeValidator:
    """Validates code samples for quality and correctness."""
    
    @staticmethod
    def validate_python_syntax(code: str) -> Tuple[bool, Optional[str]]:
        """Validate Python code syntax using ast.parse."""
        try:
            ast.parse(code)
            return True, None
        except SyntaxError as e:
            return False, f"Python syntax error: {e}"
    
    @staticmethod
    def validate_sql_with_sqlfluff(code: str, dialect: str = 'postgres') -> Tuple[bool, Optional[str]]:
        """Validate SQL code using sqlfluff if available."""
        try:
            result = subprocess.run(
                ['sqlfluff', 'lint', '--dialect', dialect],
                input=code,
                text=True,
                capture_output=True,
                timeout=5
            )
            if result.returncode == 0:
                return True, None
            else:
                return False, f"SQL lint errors: {result.stdout[:200]}"
        except (subprocess.TimeoutExpired, FileNotFoundError):
            # sqlfluff not available or timeout - skip validation
            return True, None
    
    @staticmethod
    def check_code_length(code: str) -> Tuple[bool, Optional[str]]:
        """Check code length constraints (10-150 lines after stripping comments/blanks)."""
        lines = code.split('\n')
        # Remove blank lines and comment-only lines
        code_lines = [l for l in lines if l.strip() and not l.strip().startswith(('#', '--', '//', '/*', '*'))]
        
        if len(code_lines) < 10:
            return False, f"Code too short: {len(code_lines)} lines (minimum 10)"
        if len(code_lines) > 150:
            return False, f"Code too long: {len(code_lines)} lines (maximum 150)"
        return True, None
    
    @staticmethod
    def check_content_requirements(code: str, language: str) -> Tuple[bool, Optional[str]]:
        """Check if code meets content requirements."""
        # Must contain at least one of: function definition, class definition, SELECT statement, meaningful pipeline
        patterns = [
            r'\bdef\s+\w+',  # function definition
            r'\bclass\s+\w+',  # class definition
            r'\bSELECT\b',  # SQL SELECT
            r'\.\w+\(',  # method call (for pipelines)
        ]
        
        has_required = any(re.search(pattern, code, re.IGNORECASE) for pattern in patterns)
        if not has_required:
            return False, "Code must contain function/class definition, SELECT statement, or meaningful pipeline"
        
        # Check for imports (should start with import/library)
        first_lines = code[:500]  # Check first 500 chars
        if language in ['python', 'r']:
            if not re.search(r'^(import\s+|from\s+|library\(|require\(|import\()', first_lines, re.MULTILINE):
                # Allow if it's a SQL query
                if 'SELECT' not in code.upper():
                    return False, "Code should start with import/library statements"
        
        return True, None

class Deduplicator:
    """Handles deduplication of code samples."""
    
    def __init__(self):
        self.seen_hashes = set()
    
    def get_hash(self, code: str, lines_count: int = 10) -> str:
        """Calculate SHA256 hash of first N lines of code."""
        lines = code.split('\n')[:lines_count]
        content = '\n'.join(lines)
        return hashlib.sha256(content.encode()).hexdigest()
    
    def is_duplicate(self, code: str) -> bool:
        """Check if code is a duplicate."""
        code_hash = self.get_hash(code)
        if code_hash in self.seen_hashes:
            return True
        self.seen_hashes.add(code_hash)
        return False

class JSONLWriter:
    """Writes samples to JSONL files."""
    
    def __init__(self, train_path: str, val_path: str):
        self.train_path = train_path
        self.val_path = val_path
        self.train_file = open(train_path, 'w', encoding='utf-8')
        self.val_file = open(val_path, 'w', encoding='utf-8')
        self.sample_count = 0
    
    def escape_json_string(self, text: str) -> str:
        """Escape newlines and special characters for JSON."""
        # Replace actual newlines with \n
        text = text.replace('\\', '\\\\')
        text = text.replace('"', '\\"')
        text = text.replace('\n', '\\n')
        text = text.replace('\r', '\\r')
        text = text.replace('\t', '\\t')
        return text
    
    def create_sample(self, instruction: str, code_response: str, system_prompt: str = SYSTEM_PROMPT) -> str:
        """Create a JSONL sample line."""
        # Escape newlines in code
        escaped_code = self.escape_json_string(code_response)
        escaped_instruction = self.escape_json_string(instruction)
        
        sample = {
            "text": f"<|im_start|>system\n{system_prompt}<|im_end|>\n<|im_start|>user\n{escaped_instruction}<|im_end|>\n<|im_start|>assistant\n{escaped_code}<|im_end|>"
        }
        
        return json.dumps(sample, ensure_ascii=False)
    
    def write_sample(self, instruction: str, code_response: str) -> bool:
        """Write a sample to train or validation file (90/10 split)."""
        try:
            # Validate JSON
            sample_line = self.create_sample(instruction, code_response)
            json.loads(sample_line)  # Validate
            
            # 90% train, 10% validation
            if random.random() < 0.9:
                self.train_file.write(sample_line + '\n')
                self.train_file.flush()
            else:
                self.val_file.write(sample_line + '\n')
                self.val_file.flush()
            
            self.sample_count += 1
            return True
        except Exception as e:
            logger.error(f"Error writing sample: {e}")
            return False
    
    def close(self):
        """Close files."""
        self.train_file.close()
        self.val_file.close()

class CodeCollector:
    """Main collector class that orchestrates code collection."""
    
    def __init__(self):
        self.stats = CollectionStats()
        self.validator = CodeValidator()
        self.deduplicator = Deduplicator()
        self.writer = JSONLWriter('dataset/train.jsonl', 'dataset/validation.jsonl')
        self.running = True
    
    def generate_instruction(self, code: str, language: str, library: str = None) -> str:
        """Generate instruction from raw code following plan.md rules."""
        # Extract docstring if available
        if language == 'python':
            docstring_match = re.search(r'""".*?"""|\'\'\'.*?\'\'\'', code, re.DOTALL)
            if docstring_match:
                docstring = docstring_match.group(0)
                # Clean up docstring
                docstring = re.sub(r'^["\']+|["\']+$', '', docstring)
                return docstring.strip()
        
        # Infer from function name and arguments
        func_match = re.search(r'def\s+(\w+)\s*\(([^)]*)\)', code)
        if func_match:
            func_name = func_match.group(1)
            args = func_match.group(2)
            
            # Infer task from function name
            task = self._infer_task_from_name(func_name)
            
            if library:
                return f"Write a {language} function that {task}. Use {library}. Include imports, type hints, error handling, and example usage."
            else:
                return f"Write a {language} function that {task}. Include imports, type hints, error handling, and example usage."
        
        # SQL query
        if re.search(r'\bSELECT\b', code, re.IGNORECASE):
            # Extract table names
            tables = re.findall(r'\bFROM\s+(\w+)|\bJOIN\s+(\w+)', code, re.IGNORECASE)
            table_names = [t[0] or t[1] for t in tables]
            
            if 'BIGQUERY' in code.upper() or 'bigquery' in code.lower():
                dialect = 'BigQuery'
            else:
                dialect = 'PostgreSQL'
            
            if table_names:
                return f"Write a {dialect} query that retrieves and analyzes data from {', '.join(table_names)}. Include appropriate filtering, aggregation, and sorting."
            else:
                return f"Write a {dialect} query that analyzes data with filtering, aggregation, and window functions."
        
        # Default instruction
        return f"Write a {language} script that performs data analysis and processing. Include all necessary imports and example usage."
    
    def _infer_task_from_name(self, func_name: str) -> str:
        """Infer task description from function name."""
        name_lower = func_name.lower()
        
        if 'analyze' in name_lower or 'analysis' in name_lower:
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
        elif 'save' in name_lower or 'write' in name_lower:
            return "saves and writes processed data"
        else:
            return "processes and manipulates data efficiently"
    
    def categorize_sample(self, code: str, language_hint: str = None) -> str:
        """Categorize code sample into appropriate bucket."""
        code_lower = code.lower()
        
        # Check for language indicators
        if language_hint:
            lang = language_hint.lower()
        elif 'library(polars)' in code_lower or 'import polars' in code_lower or 'pl\$' in code_lower:
            lang = 'r' if 'library' in code_lower else 'python'
        elif 'import pandas' in code_lower or 'import numpy' in code_lower:
            lang = 'python'
        elif 'library(' in code_lower or 'require(' in code_lower or 'dplyr' in code_lower:
            lang = 'r'
        elif 'SELECT' in code.upper():
            lang = 'sql'
        else:
            # Try to infer from syntax
            if re.search(r'^\s*(import|from)\s+', code, re.MULTILINE):
                lang = 'python'
            elif re.search(r'^\s*library\(|require\(', code, re.MULTILINE):
                lang = 'r'
            elif re.search(r'^\s*SELECT\b', code, re.IGNORECASE | re.MULTILINE):
                lang = 'sql'
            else:
                lang = 'unknown'
        
        # Check for specific libraries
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
            if 'BIGQUERY' in code_upper or '`' in code:  # Backticks often used in BigQuery
                return 'sql_bigquery'
            else:
                return 'sql_postgresql'
        
        return 'python_other'  # Default
    
    def validate_sample(self, instruction: str, code: str, category: str) -> Tuple[bool, List[str]]:
        """Validate a complete sample."""
        errors = []
        
        # Check instruction length
        if len(instruction.split()) < 10:
            errors.append("Instruction must be at least 10 words")
        
        # Check code length
        valid, msg = self.validator.check_code_length(code)
        if not valid:
            errors.append(msg)
        
        # Check for credentials/PII
        if re.search(r'(password|secret|key|token|api_key)\s*[=:]\s*["\'][^"\'\n]{8,}', code, re.IGNORECASE):
            errors.append("Code contains potential credentials or API keys")
        
        # Language-specific validation
        if category.startswith('python'):
            valid, msg = self.validator.validate_python_syntax(code)
            if not valid:
                errors.append(msg)
        
        if category.startswith('sql'):
            dialect = 'postgres' if category == 'sql_postgresql' else 'bigquery'
            valid, msg = self.validator.validate_sql_with_sqlfluff(code, dialect)
            if not valid and msg:
                errors.append(msg)
        
        # Check content requirements
        language = category.split('_')[0]
        valid, msg = self.validator.check_content_requirements(code, language)
        if not valid:
            errors.append(msg)
        
        # Check deduplication
        if self.deduplicator.is_duplicate(code):
            errors.append("Duplicate code detected")
        
        return len(errors) == 0, errors
    
    def add_sample(self, instruction: str, code: str, category: str = None) -> bool:
        """Add a validated sample to the dataset."""
        if category is None:
            category = self.categorize_sample(code)
        
        # Validate
        valid, errors = self.validate_sample(instruction, code, category)
        if not valid:
            self.stats.errors_encountered.extend(errors)
            logger.warning(f"Sample rejected: {errors}")
            return False
        
        # Check bucket limits
        if self.stats.per_bucket[category] >= BUCKETS[category]['target_n']:
            logger.info(f"Bucket {category} already at target ({BUCKETS[category]['target_n']})")
            return False
        
        # Write sample
        if self.writer.write_sample(instruction, code):
            self.stats.total_samples += 1
            self.stats.per_bucket[category] += 1
            logger.info(f"Added sample to {category} (total: {self.stats.total_samples})")
            return True
        
        return False
    
    def should_stop(self) -> Tuple[bool, str]:
        """Check if collection should stop."""
        # Check total samples
        if self.stats.total_samples >= TOTAL_TARGET:
            return True, f"Reached target of {TOTAL_TARGET} total samples"
        
        # Check if all buckets have minimums
        all_min_met = all(
            self.stats.per_bucket[bucket] >= BUCKETS[bucket]['target_n']
            for bucket in BUCKETS
        )
        if all_min_met:
            return True, "All bucket targets satisfied"
        
        # Check runtime (4 hours)
        start = datetime.fromisoformat(self.stats.start_time)
        runtime = (datetime.now() - start).total_seconds()
        if runtime > 4 * 3600:
            return True, f"Runtime exceeded 4 hours ({runtime/3600:.1f}h)"
        
        return False, ""
    
    def save_stats(self):
        """Save collection statistics."""
        stats_data = {
            'total_samples': self.stats.total_samples,
            'per_bucket': self.stats.per_bucket,
            'sources_used': list(set(self.stats.sources_used)),
            'errors_encountered': self.stats.errors_encountered[-100:],  # Last 100 errors
            'dedup_count': self.stats.dedup_count,
            'start_time': self.stats.start_time,
            'end_time': datetime.now().isoformat(),
            'runtime_hours': (datetime.now() - datetime.fromisoformat(self.stats.start_time)).total_seconds() / 3600
        }
        
        with open('dataset/collection_log.json', 'w') as f:
            json.dump(stats_data, f, indent=2)
        
        logger.info(f"Statistics saved. Total samples: {self.stats.total_samples}")
    
    def close(self):
        """Clean up resources."""
        self.writer.close()
        self.save_stats()

# Example usage and test samples
def create_example_samples():
    """Create example samples for testing."""
    collector = CodeCollector()
    
    # Python Polars example
    py_polars_code = '''import polars as pl

def analyze_sales(filepath: str) -> pl.DataFrame:
    """Read sales CSV and compute category-level profit metrics using Polars LazyFrame."""
    result = (
        pl.scan_csv(filepath)  # lazy read — no data loaded yet
        .filter(pl.col('sales') > 1000)  # push predicate down to scan
        .with_columns(
            (pl.col('profit') / pl.col('sales')).alias('profit_margin')  # derived column
        )
        .group_by('category')
        .agg([
            pl.col('sales').mean().alias('avg_sales'),       # mean per category
            pl.col('profit').sum().alias('total_profit'),    # total profit
            pl.col('profit_margin').mean().alias('avg_margin')
        ])
        .sort('avg_sales', descending=True)
        .collect()  # trigger execution
    )
    return result

if __name__ == '__main__':
    # Example usage
    df = analyze_sales('sales_data.csv')
    print(df)
    print(f'\\nTop category: {df[0, "category"]} with avg sales {df[0, "avg_sales"]:.2f}')'''
    
    py_polars_instruction = "Using the Polars Python library, write a LazyFrame pipeline that reads a CSV file, filters rows where sales exceed 1000, adds a profit_margin column as profit divided by sales, groups by category to compute mean sales and total profit, then collects and prints the result."
    
    collector.add_sample(py_polars_instruction, py_polars_code, 'python_polars')
    
    # R Polars example
    r_polars_code = '''library(polars)

# Sample data
df_raw <- data.frame(
  region   = c('North', 'South', 'East', 'West', 'North', 'South'),
  revenue  = c(6000, 4500, 7200, 5100, 3200, 8100),
  cost     = c(3000, 2500, 4000, 2800, 1800, 4200)
)

# Convert to Polars LazyFrame and build pipeline
result <- pl$LazyFrame(df_raw)$
  filter(pl$col('revenue') > 5000)$          # keep high-revenue rows
  with_columns(
    ((pl$col('revenue') - pl$col('cost')) /
       pl$col('revenue'))$alias('margin')     # compute profit margin
  )$
  group_by('region')$
  agg(
    pl$col('revenue')$mean()$alias('avg_revenue'),
    pl$col('margin')$mean()$alias('avg_margin')
  )$
  sort('avg_revenue', descending = TRUE)$
  collect()  # trigger lazy execution

print(result)'''
    
    r_polars_instruction = "Using the R polars package, create a LazyFrame from a data frame, filter rows where revenue is above 5000, add a margin column, group by region, and collect the aggregated result."
    
    collector.add_sample(r_polars_instruction, r_polars_code, 'r_polars')
    
    # PostgreSQL example
    pg_code = '''-- Analyze sales performance by region with window functions
SELECT 
    region,
    product_category,
    SUM(sales_amount) as total_sales,
    AVG(sales_amount) as avg_sales,
    COUNT(*) as transaction_count,
    SUM(SUM(sales_amount)) OVER (PARTITION BY region) as region_total,
    ROUND(
        100.0 * SUM(sales_amount) / SUM(SUM(sales_amount)) OVER (PARTITION BY region),
        2
    ) as pct_of_region
FROM sales_transactions
WHERE transaction_date >= CURRENT_DATE - INTERVAL '90 days'
    AND status = 'completed'
GROUP BY region, product_category
HAVING SUM(sales_amount) > 10000
ORDER BY region, total_sales DESC;'''
    
    pg_instruction = "Write a PostgreSQL query that analyzes sales performance by region and product category using window functions, filtering for completed transactions in the last 90 days."
    
    collector.add_sample(pg_instruction, pg_code, 'sql_postgresql')
    
    # BigQuery example
    bq_code = '''-- Customer lifetime value analysis with BigQuery ML
CREATE OR REPLACE MODEL `project.dataset.customer_ltv_model`
OPTIONS(
  model_type='linear_reg',
  input_label_cols=['total_spent']
) AS
SELECT
  customer_id,
  COUNT(DISTINCT order_id) as order_count,
  SUM(order_value) as total_spent,
  AVG(order_value) as avg_order_value,
  DATE_DIFF(MAX(order_date), MIN(order_date), DAY) as customer_lifetime_days,
  EXTRACT(YEAR FROM CURRENT_DATE()) - EXTRACT(YEAR FROM MIN(order_date)) as years_as_customer
FROM
  `project.dataset.orders`
WHERE
  order_date >= DATE_SUB(CURRENT_DATE(), INTERVAL 2 YEAR)
GROUP BY
  customer_id
HAVING
  COUNT(DISTINCT order_id) >= 3;

-- Make predictions
SELECT *
FROM ML.PREDICT(
  MODEL `project.dataset.customer_ltv_model`,
  TABLE `project.dataset.new_customers`
);'''
    
    bq_instruction = "Write a BigQuery query that creates a linear regression model to predict customer lifetime value using order history, then makes predictions on new customers."
    
    collector.add_sample(bq_instruction, bq_code, 'sql_bigquery')
    
    collector.close()
    
    return collector

if __name__ == '__main__':
    print("Creating example samples for validation...")
    collector = create_example_samples()
    print(f"\nCollection complete!")
    print(f"Total samples: {collector.stats.total_samples}")
    print(f"Per bucket: {collector.stats.per_bucket}")
    print(f"Errors: {len(collector.stats.errors_encountered)}")
    print(f"\nFiles created:")
    print("  - dataset/train.jsonl")
    print("  - dataset/validation.jsonl")
    print("  - dataset/collection_log.json")