# Code Dataset Collection for Qwen 2.5 Coder 3B Fine-tuning

This repository contains tools and scripts for collecting high-quality code samples in JSONL format for fine-tuning Qwen 2.5 Coder 3B. The dataset focuses on Python, R, SQL (PostgreSQL and BigQuery dialect) code samples from publicly available internet sources.

## Overview

The collection system gathers code samples from multiple sources:
- **GitHub**: Public repositories with permissive licenses (MIT, Apache-2.0, BSD)
- **Stack Overflow**: Accepted answers with score ≥ 3
- **Polars Documentation**: Official examples from Python and R documentation
- **Hugging Face Datasets**: Curated code instruction datasets

## Dataset Format

Each sample is a JSON object on a single line (JSONL format) with the following structure:

```json
{
  "text": "<|im_start|>system\nYou are a data science coding assistant. Provide complete, runnable code with imports, inline comments, and example usage. Do not truncate the code.<|im_end|>\n<|im_start|>user\n{instruction}<|im_end|>\n<|im_start|>assistant\n{code_response}<|im_end|>"
}
```

### Key Requirements

- **System Prompt**: Fixed system message embedded in every sample
- **Instruction**: Natural language task description (≥10 words, no markdown)
- **Code Response**: Raw code only (no markdown fences, no explanations)
- **Code must**:
  - Start with import/library statements
  - Include inline comments
  - Include example usage
  - Be 10-150 lines (after stripping comments/blanks)
  - Be syntactically valid
  - Contain function/class definition, SELECT, or meaningful pipeline

## Target Distribution

| Bucket | Language/Library | Target % | Target N |
|--------|-----------------|----------|----------|
| python_pandas | Python – pandas | 20% | 2,000 |
| python_polars | Python – polars | 15% | 1,500 |
| python_other | Python – other | 5% | 500 |
| r_tidyverse | R – tidyverse/base | 10% | 1,000 |
| r_polars | R – polars | 5% | 500 |
| sql_postgresql | SQL – PostgreSQL | 25% | 2,500 |
| sql_bigquery | SQL – BigQuery | 20% | 2,000 |
| **TOTAL** | | **100%** | **10,000** |

## Project Structure

```
.
├── collector.py              # Core collection and validation logic
├── web_collector.py          # Web-based collection from multiple sources
├── plan.md                   # Detailed collection plan and specifications
├── README.md                 # This file
└── dataset/
    ├── train.jsonl           # 90% of samples (training set)
    ├── validation.jsonl      # 10% of samples (validation set)
    └── collection_log.json   # Collection statistics and errors
```

## Usage

### Basic Collection

Run the example collector to generate sample data:

```bash
python3 collector.py
```

This creates example samples in all target categories.

### Web-Based Collection

Collect samples from web sources:

```bash
python3 web_collector.py
```

This collects from:
- Stack Overflow (Python/R Polars, PostgreSQL, BigQuery)
- Polars documentation (Python and R examples)
- Hugging Face datasets (code instruction datasets)

### Custom Collection

```python
from collector import CodeCollector

collector = CodeCollector()

# Add a sample
instruction = "Write a Python function to analyze sales data using Polars"
code = '''import polars as pl

def analyze_sales(filepath: str) -> pl.DataFrame:
    """Analyze sales data."""
    return (
        pl.scan_csv(filepath)
        .filter(pl.col('sales') > 1000)
        .group_by('category')
        .agg(pl.col('sales').sum())
        .collect()
    )

if __name__ == '__main__':
    df = analyze_sales('data.csv')
    print(df)'''

collector.add_sample(instruction, code, 'python_polars')

# Save and close
collector.close()
```

## Validation Rules

### Code Quality Checks

1. **Syntax Validation**
   - Python: `ast.parse()` validation
   - SQL: `sqlfluff lint` (if available)

2. **Length Requirements**
   - Minimum: 10 lines (excluding comments/blanks)
   - Maximum: 150 lines

3. **Content Requirements**
   - Must contain: function/class definition, SELECT, or pipeline
   - Must start with import/library statements
   - No credentials, API keys, or PII

4. **Instruction Requirements**
   - Minimum 10 words
   - Complete, standalone task description
   - No markdown or code references

### Deduplication

- SHA256 hash of first 10 lines
- Skips duplicates automatically

## Output Files

### train.jsonl
Contains 90% of collected samples. Used for model training.

### validation.jsonl
Contains 10% of collected samples. Used for model validation.

### collection_log.json
Statistics including:
- Total samples collected
- Per-bucket counts
- Sources used
- Errors encountered
- Deduplication count
- Runtime information

## Quality Filters

Samples are rejected if they:
- Fail syntax validation
- Are too short (<10 lines) or too long (>150 lines)
- Lack required content (functions, SELECT, pipelines)
- Don't start with imports
- Contain credentials or PII
- Are duplicates (SHA256 match)

## Stopping Criteria

Collection stops when ANY condition is met:
- 10,000 total samples written
- All per-bucket minimums satisfied
- Runtime > 4 hours
- API quota exhausted with no fallback


## Best Practices

### For Python Polars
```python
import polars as pl

# Prefer LazyFrame for pipelines
result = (
    pl.scan_csv('data.csv')
    .filter(pl.col('value') > 0)
    .with_columns((pl.col('x') * 2).alias('x_doubled'))
    .group_by('category')
    .agg(pl.col('value').mean())
    .collect()
)
```

### For R Polars
```r
library(polars)

# Use pl$ prefix and method chaining
result <- pl$LazyFrame(df)$
  filter(pl$col("x") > 0)$
  group_by("category")$  
  agg(pl$col("value")$mean())$
  collect()
```

### For SQL
```sql
-- PostgreSQL
SELECT category, SUM(sales) as total
FROM transactions
WHERE date >= CURRENT_DATE - INTERVAL '30 days'
GROUP BY category;

-- BigQuery
CREATE MODEL `project.model`
OPTIONS(model_type='linear_reg') AS
SELECT x, y FROM `project.dataset.table`;
```

## Monitoring Progress

Check collection statistics:

```bash
cat dataset/collection_log.json | python3 -m json.tool
```

View sample count:

```bash
wc -l dataset/train.jsonl dataset/validation.jsonl
```

## Troubleshooting

### Common Issues

1. **"Code too short" error**
   - Ensure code has ≥10 substantive lines
   - Add comments, error handling, or example usage

2. **"Code should start with import" error**
   - Add import statements at the beginning
   - For SQL, ensure it starts with SELECT or other SQL keyword

3. **"Duplicate code detected" error**
   - Code is too similar to existing samples
   - Modify or skip the sample

4. **Syntax validation failures**
   - Check Python code with `python3 -m py_compile`
   - Check SQL with `sqlfluff lint`

## Contributing

When adding new collection sources:
1. Follow the existing code structure
2. Implement proper error handling
3. Add validation for new code types
4. Update documentation
5. Test with sample data

## Performance Considerations

- Rate limiting: 1 second between API calls
- Batch processing for large datasets
- Efficient deduplication with SHA256 hashing
- Streaming JSONL writes to minimize memory usage

## Future Enhancements

- Real-time GitHub API integration
- Stack Exchange API for live Stack Overflow queries
- Automated Polars documentation scraping
- Direct Hugging Face datasets integration
- Parallel collection from multiple sources
- Advanced code quality scoring
- Automated instruction generation improvements