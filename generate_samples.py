#!/usr/bin/env python3
"""
Generate diverse code samples across all target buckets.
"""

import json
import random
from collector import CodeCollector, SYSTEM_PROMPT, BUCKETS

def generate_python_pandas_samples(collector):
    """Generate Python pandas samples."""
    samples = [
        {
            'instruction': 'Write a Python script using pandas to load a CSV file, clean missing values, and calculate summary statistics for numerical columns.',
            'code': '''import pandas as pd
import numpy as np

def load_and_clean_data(filepath: str) -> pd.DataFrame:
    """Load CSV data, clean missing values, and compute statistics."""
    # Load data
    df = pd.read_csv(filepath)
    
    # Display initial info
    print("Initial data shape:", df.shape)
    print("\\nMissing values per column:")
    print(df.isnull().sum())
    
    # Clean missing values
    # For numeric columns, fill with median
    numeric_cols = df.select_dtypes(include=[np.number]).columns
    for col in numeric_cols:
        if df[col].isnull().any():
            median_val = df[col].median()
            df[col].fillna(median_val, inplace=True)
    
    # For categorical columns, fill with mode
    categorical_cols = df.select_dtypes(include=['object']).columns
    for col in categorical_cols:
        if df[col].isnull().any():
            mode_val = df[col].mode()[0] if not df[col].mode().empty else 'Unknown'
            df[col].fillna(mode_val, inplace=True)
    
    # Calculate summary statistics
    print("\\nSummary statistics for numerical columns:")
    print(df[numeric_cols].describe())
    
    print("\\nCleaned data shape:", df.shape)
    return df

if __name__ == '__main__':
    # Example usage
    df = load_and_clean_data('sales_data.csv')
    print("\\nFirst 5 rows:")
    print(df.head())'''
        },
        {
            'instruction': 'Create a Python pandas function that merges multiple DataFrames, performs groupby operations, and creates pivot tables for sales analysis.',
            'code': '''import pandas as pd
import numpy as np

def analyze_sales_data(orders_file: str, customers_file: str, products_file: str) -> dict:
    """Merge sales data and create comprehensive analysis with pivot tables."""
    # Load data
    orders = pd.read_csv(orders_file)
    customers = pd.read_csv(customers_file)
    products = pd.read_csv(products_file)
    
    # Merge DataFrames
    merged = orders.merge(customers, on='customer_id', how='left')
    merged = merged.merge(products, on='product_id', how='left')
    
    # Group by operations
    sales_by_category = merged.groupby('category').agg({
        'sales_amount': ['sum', 'mean', 'count'],
        'quantity': 'sum'
    }).round(2)
    
    sales_by_region = merged.groupby('region').agg({
        'sales_amount': 'sum',
        'customer_id': 'nunique'
    }).rename(columns={'customer_id': 'unique_customers'})
    
    # Create pivot table
    pivot_table = pd.pivot_table(
        merged,
        values='sales_amount',
        index='category',
        columns='region',
        aggfunc='sum',
        fill_value=0,
        margins=True,
        margins_name='Total'
    )
    
    # Time series analysis
    merged['order_date'] = pd.to_datetime(merged['order_date'])
    monthly_sales = merged.groupby(pd.Grouper(key='order_date', freq='M'))['sales_amount'].sum()
    
    return {
        'sales_by_category': sales_by_category,
        'sales_by_region': sales_by_region,
        'pivot_table': pivot_table,
        'monthly_sales': monthly_sales
    }

if __name__ == '__main__':
    # Example usage with sample data
    results = analyze_sales_data('orders.csv', 'customers.csv', 'products.csv')
    print("Sales by Category:")
    print(results['sales_by_category'])
    print("\\nPivot Table:")
    print(results['pivot_table'])'''
        }
    ]
    
    for sample in samples:
        collector.add_sample(sample['instruction'], sample['code'], 'python_pandas')

def generate_python_other_samples(collector):
    """Generate Python other samples (non-pandas, non-polars)."""
    samples = [
        {
            'instruction': 'Write a Python script using NumPy and SciPy to perform statistical analysis and hypothesis testing on experimental data.',
            'code': '''import numpy as np
from scipy import stats
from scipy.stats import ttest_ind

def analyze_experiment_data(control_group: np.ndarray, treatment_group: np.ndarray) -> dict:
    """Perform comprehensive statistical analysis on experimental data."""
    results = {}
    
    # Descriptive statistics
    results['control_mean'] = np.mean(control_group)
    results['control_std'] = np.std(control_group, ddof=1)
    results['treatment_mean'] = np.mean(treatment_group)
    results['treatment_std'] = np.std(treatment_group, ddof=1)
    
    # Normality tests
    _, control_shapiro = stats.shapiro(control_group)
    _, treatment_shapiro = stats.shapiro(treatment_group)
    results['control_normal'] = control_shapiro > 0.05
    results['treatment_normal'] = treatment_shapiro > 0.05
    
    # T-test for independent samples
    t_stat, p_value = ttest_ind(control_group, treatment_group)
    results['t_statistic'] = t_stat
    results['p_value'] = p_value
    results['significant'] = p_value < 0.05
    
    # Effect size (Cohen's d)
    pooled_std = np.sqrt(
        ((len(control_group) - 1) * results['control_std']**2 +
         (len(treatment_group) - 1) * results['treatment_std']**2) /
        (len(control_group) + len(treatment_group) - 2)
    )
    results['cohens_d'] = (results['treatment_mean'] - results['control_mean']) / pooled_std
    
    # Confidence intervals
    confidence_level = 0.95
    df = len(control_group) + len(treatment_group) - 2
    t_critical = stats.t.ppf((1 + confidence_level) / 2, df)
    
    mean_diff = results['treatment_mean'] - results['control_mean']
    se_diff = pooled_std * np.sqrt(1/len(control_group) + 1/len(treatment_group))
    results['ci_lower'] = mean_diff - t_critical * se_diff
    results['ci_upper'] = mean_diff + t_critical * se_diff
    
    return results

def perform_regression_analysis(x: np.ndarray, y: np.ndarray) -> dict:
    """Perform linear regression analysis."""
    # Linear regression
    slope, intercept, r_value, p_value, std_err = stats.linregress(x, y)
    
    # Predictions
    y_pred = slope * x + intercept
    
    # R-squared
    r_squared = r_value**2
    
    # Residuals
    residuals = y - y_pred
    
    return {
        'slope': slope,
        'intercept': intercept,
        'r_squared': r_squared,
        'p_value': p_value,
        'std_error': std_err,
        'predictions': y_pred,
        'residuals': residuals
    }

if __name__ == '__main__':
    # Generate sample data
    np.random.seed(42)
    control = np.random.normal(100, 15, 30)
    treatment = np.random.normal(108, 15, 30)
    
    # Analyze experiment
    results = analyze_experiment_data(control, treatment)
    print("Statistical Analysis Results:")
    for key, value in results.items():
        print(f"{key}: {value}")
    
    # Regression example
    x = np.array([1, 2, 3, 4, 5, 6, 7, 8, 9, 10])
    y = 2.5 * x + np.random.normal(0, 2, 10)
    reg_results = perform_regression_analysis(x, y)
    print(f"\\nRegression R-squared: {reg_results['r_squared']:.4f}")'''
        }
    ]
    
    for sample in samples:
        collector.add_sample(sample['instruction'], sample['code'], 'python_other')

def generate_r_tidyverse_samples(collector):
    """Generate R tidyverse/base samples."""
    samples = [
        {
            'instruction': 'Write an R script using tidyverse packages to perform data wrangling and visualization on a dataset.',
            'code': '''library(tidyverse)
library(ggplot2)
library(dplyr)
library(tidyr)

analyze_survey_data <- function(filepath) {
  # Read data
  survey_data <- read_csv(filepath)
  
  # Data wrangling
  cleaned_data <- survey_data %>%
    # Remove rows with missing critical values
    drop_na(age, income, satisfaction) %>%
    
    # Create new variables
    mutate(
      age_group = case_when(
        age < 25 ~ "18-24",
        age >= 25 & age < 35 ~ "25-34",
        age >= 35 & age < 45 ~ "35-44",
        age >= 45 & age < 55 ~ "45-54",
        age >= 55 ~ "55+"
      ),
      income_category = case_when(
        income < 30000 ~ "Low",
        income >= 30000 & income < 60000 ~ "Medium",
        income >= 60000 & income < 100000 ~ "High",
        income >= 100000 ~ "Very High"
      )
    ) %>%
    
    # Filter outliers
    filter(income > 0, income < 500000) %>%
    
    # Group and summarize
    group_by(age_group, income_category) %>%
    summarise(
      mean_satisfaction = mean(satisfaction, na.rm = TRUE),
      median_income = median(income, na.rm = TRUE),
      count = n(),
      .groups = 'drop'
    ) %>%
    
    # Arrange by satisfaction
    arrange(desc(mean_satisfaction))
  
  return(cleaned_data)
}

create_visualizations <- function(data) {
  # Scatter plot with trend line
  p1 <- ggplot(data, aes(x = age, y = income, color = satisfaction)) +
    geom_point(alpha = 0.6) +
    geom_smooth(method = "lm", se = TRUE) +
    labs(
      title = "Age vs Income Colored by Satisfaction",
      x = "Age",
      y = "Income",
      color = "Satisfaction Score"
    ) +
    theme_minimal()
  
  # Box plot
  p2 <- ggplot(data, aes(x = age_group, y = satisfaction, fill = age_group)) +
    geom_boxplot() +
    labs(
      title = "Satisfaction Distribution by Age Group",
      x = "Age Group",
      y = "Satisfaction Score"
    ) +
    theme_minimal() +
    theme(legend.position = "none")
  
  # Histogram
  p3 <- ggplot(data, aes(x = income)) +
    geom_histogram(bins = 30, fill = "steelblue", color = "white") +
    scale_x_log10() +
    labs(
      title = "Income Distribution (Log Scale)",
      x = "Income",
      y = "Count"
    ) +
    theme_minimal()
  
  return(list(scatter = p1, boxplot = p2, histogram = p3))
}

if (!interactive()) {
  cat("Functions defined successfully. Load data to run analysis.\\n")
}'''
        },
        {
            'instruction': 'Create an R script using data.table for efficient data manipulation and aggregation on large datasets.',
            'code': '''library(data.table)

# Efficient data manipulation with data.table
analyze_large_dataset <- function(filepath) {
  # Read data efficiently
  dt <- fread(filepath)
  
  # Display structure
  print("Dataset dimensions:")
  print(dim(dt))
  
  # Set keys for faster operations
  setkey(dt, customer_id, transaction_date)
  
  # Efficient filtering and aggregation
  summary_stats <- dt[
    amount > 0 & !is.na(category),
    .(
      total_amount = sum(amount),
      avg_amount = mean(amount),
      transaction_count = .N,
      unique_customers = uniqueN(customer_id)
    ),
    by = category
  ][
    order(-total_amount)
  ]
  
  # Rolling calculations
  dt[, rolling_avg_7 := frollmean(amount, 7, align = "right", fill = NA), by = customer_id]
  
  # Cumulative sums
  dt[, cum_amount := cumsum(amount), by = customer_id]
  
  # Fast joins
  customer_info <- data.table(
    customer_id = unique(dt$customer_id),
    segment = sample(c("Premium", "Standard", "Basic"), 
                     uniqueN(dt$customer_id), replace = TRUE)
  )
  
  setkey(customer_info, customer_id)
  dt <- customer_info[dt]
  
  # Chained operations
  monthly_summary <- dt[
    year(transaction_date) == 2023,
    .(
      total_revenue = sum(amount),
      avg_transaction = mean(amount),
      customer_count = uniqueN(customer_id)
    ),
    by = .(month = month(transaction_date), segment)
  ][
    order(month, -total_revenue)
  ]
  
  return(list(
    summary = summary_stats,
    monthly = monthly_summary,
    detailed = dt
  ))
}

# Memory-efficient operations
process_in_chunks <- function(filepath, chunk_size = 100000) {
  # Process large files in chunks
  result <- list()
  chunk_num <- 0
  
  con <- file(filepath, "r")
  header <- readLines(con, n = 1)
  
  while(TRUE) {
    chunk <- fread(text = readLines(con, n = chunk_size))
    if(nrow(chunk) == 0) break
    
    chunk_num <- chunk_num + 1
    
    # Process chunk
    processed <- chunk[
      !is.na(amount),
      .(total = sum(amount), count = .N),
      by = category
    ]
    
    result[[chunk_num]] <- processed
  }
  
  close(con)
  
  # Combine results
  final_result <- rbindlist(result)
  final_result <- final_result[
    , .(total = sum(total), count = sum(count)),
    by = category
  ]
  
  return(final_result)
}

if (!interactive()) {
  cat("Data.table functions loaded successfully.\\n")
}'''
        }
    ]
    
    for sample in samples:
        collector.add_sample(sample['instruction'], sample['code'], 'r_tidyverse')

def generate_sql_postgresql_samples(collector):
    """Generate PostgreSQL samples."""
    samples = [
        {
            'instruction': 'Write a PostgreSQL query using window functions, CTEs, and advanced aggregation to analyze sales performance across regions and time periods.',
            'code': '''-- Comprehensive sales analysis with window functions and CTEs
WITH monthly_sales AS (
  SELECT 
    region,
    DATE_TRUNC('month', order_date) as month,
    SUM(sales_amount) as monthly_revenue,
    COUNT(DISTINCT customer_id) as unique_customers,
    COUNT(*) as total_orders
  FROM sales_transactions
  WHERE order_date >= CURRENT_DATE - INTERVAL '12 months'
    AND status = 'completed'
  GROUP BY region, DATE_TRUNC('month', order_date)
),

region_rankings AS (
  SELECT 
    region,
    month,
    monthly_revenue,
    unique_customers,
    total_orders,
    -- Running totals
    SUM(monthly_revenue) OVER (
      PARTITION BY region 
      ORDER BY month 
      ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) as cumulative_revenue,
    -- Moving averages
    AVG(monthly_revenue) OVER (
      PARTITION BY region 
      ORDER BY month 
      ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
    ) as moving_avg_3m,
    -- Rank regions by revenue each month
    RANK() OVER (
      PARTITION BY month 
      ORDER BY monthly_revenue DESC
    ) as monthly_rank,
    -- Previous month comparison
    LAG(monthly_revenue, 1) OVER (
      PARTITION BY region 
      ORDER BY month
    ) as prev_month_revenue
  FROM monthly_sales
)

-- Final comprehensive report
SELECT 
  rr.region,
  TO_CHAR(rr.month, 'YYYY-MM') as month,
  rr.monthly_revenue,
  rr.cumulative_revenue,
  rr.moving_avg_3m,
  ROUND(
    100.0 * (rr.monthly_revenue - COALESCE(rr.prev_month_revenue, 0)) / 
    NULLIF(rr.prev_month_revenue, 0), 
    2
  ) as pct_change_from_prev_month,
  rr.monthly_rank,
  rr.unique_customers,
  rr.total_orders
FROM region_rankings rr
WHERE rr.month = (SELECT MAX(month) FROM region_rankings)
ORDER BY rr.monthly_revenue DESC;'''
        },
        {
            'instruction': 'Create PostgreSQL stored procedures and triggers for managing inventory levels, order processing, and automatic stock updates.',
            'code': '''-- Inventory management system with stored procedures and triggers

-- Create tables
CREATE TABLE IF NOT EXISTS products (
  product_id SERIAL PRIMARY KEY,
  sku VARCHAR(50) UNIQUE NOT NULL,
  name VARCHAR(200) NOT NULL,
  price DECIMAL(10, 2) NOT NULL CHECK (price >= 0),
  stock_quantity INTEGER NOT NULL DEFAULT 0 CHECK (stock_quantity >= 0),
  reorder_level INTEGER NOT NULL DEFAULT 10 CHECK (reorder_level >= 0),
  is_active BOOLEAN NOT NULL DEFAULT TRUE,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS orders (
  order_id SERIAL PRIMARY KEY,
  customer_id INTEGER NOT NULL,
  order_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  status VARCHAR(20) DEFAULT 'pending',
  total_amount DECIMAL(10, 2) DEFAULT 0 CHECK (total_amount >= 0)
);

CREATE TABLE IF NOT EXISTS order_items (
  order_item_id SERIAL PRIMARY KEY,
  order_id INTEGER REFERENCES orders(order_id) ON DELETE CASCADE,
  product_id INTEGER REFERENCES products(product_id),
  quantity INTEGER NOT NULL CHECK (quantity > 0),
  unit_price DECIMAL(10, 2) NOT NULL CHECK (unit_price >= 0)
);

-- Function to process order and update inventory
CREATE OR REPLACE FUNCTION process_order(
  p_customer_id INTEGER,
  p_items JSONB
) RETURNS TABLE (
  order_id INTEGER,
  total_amount DECIMAL(10, 2),
  status TEXT
) AS $$
DECLARE
  v_order_id INTEGER;
  v_total DECIMAL(10, 2) := 0;
  v_item JSONB;
  v_product_id INTEGER;
  v_quantity INTEGER;
  v_price DECIMAL(10, 2);
  v_stock INTEGER;
BEGIN
  -- Validate all items first
  FOR v_item IN SELECT * FROM jsonb_array_elements(p_items)
  LOOP
    v_product_id := (v_item->>'product_id')::INTEGER;
    v_quantity := (v_item->>'quantity')::INTEGER;
    
    -- Check product exists and is active
    SELECT stock_quantity, price INTO v_stock, v_price
    FROM products
    WHERE product_id = v_product_id AND is_active = TRUE;
    
    IF NOT FOUND THEN
      RAISE EXCEPTION 'Product % not found or inactive', v_product_id;
    END IF;
    
    -- Check stock availability
    IF v_stock < v_quantity THEN
      RAISE EXCEPTION 'Insufficient stock for product %', v_product_id;
    END IF;
    
    v_total := v_total + (v_price * v_quantity);
  END LOOP;
  
  -- Create order
  INSERT INTO orders (customer_id, total_amount)
  VALUES (p_customer_id, v_total)
  RETURNING order_id INTO v_order_id;
  
  -- Add order items and update inventory
  FOR v_item IN SELECT * FROM jsonb_array_elements(p_items)
  LOOP
    v_product_id := (v_item->>'product_id')::INTEGER;
    v_quantity := (v_item->>'quantity')::INTEGER;
    
    SELECT price INTO v_price
    FROM products WHERE product_id = v_product_id;
    
    -- Add order item
    INSERT INTO order_items (order_id, product_id, quantity, unit_price)
    VALUES (v_order_id, v_product_id, v_quantity, v_price);
    
    -- Update product stock
    UPDATE products
    SET stock_quantity = stock_quantity - v_quantity
    WHERE product_id = v_product_id;
  END LOOP;
  
  RETURN QUERY SELECT v_order_id, v_total, 'processing'::TEXT;
END;
$$ LANGUAGE plpgsql;'''
        }
    ]
    
    for sample in samples:
        collector.add_sample(sample['instruction'], sample['code'], 'sql_postgresql')

def generate_sql_bigquery_samples(collector):
    """Generate BigQuery samples."""
    samples = [
        {
            'instruction': 'Write BigQuery SQL queries using ML models, partitioned tables, and advanced analytics functions for customer behavior analysis.',
            'code': '''-- BigQuery ML for customer lifetime value prediction
-- Create partitioned and clustered table for optimal performance
CREATE OR REPLACE TABLE `project.dataset.customer_transactions`
PARTITION BY DATE(transaction_date)
CLUSTER BY customer_id, product_category
AS
SELECT
  customer_id,
  transaction_id,
  transaction_date,
  product_category,
  sales_amount,
  quantity,
  unit_price,
  region,
  country
FROM `project.dataset.source_transactions`
WHERE transaction_date >= DATE_SUB(CURRENT_DATE(), INTERVAL 2 YEAR);

-- Create feature engineering view
CREATE OR REPLACE VIEW `project.dataset.customer_features` AS
SELECT
  customer_id,
  DATE_DIFF(CURRENT_DATE(), MAX(transaction_date), DAY) as recency_days,
  COUNT(DISTINCT transaction_id) as transaction_count,
  SUM(sales_amount) as total_spent,
  AVG(sales_amount) as avg_order_value,
  COUNT(DISTINCT product_category) as unique_categories,
  ANY_VALUE(region) as region,
  CASE WHEN DATE_DIFF(CURRENT_DATE(), MAX(transaction_date), DAY) > 90 
    THEN 1 ELSE 0 END as churned
FROM `project.dataset.customer_transactions`
GROUP BY customer_id
HAVING transaction_count >= 3;

-- Create linear regression model for CLV prediction
CREATE OR REPLACE MODEL `project.dataset.clv_prediction_model`
OPTIONS(
  model_type='linear_reg',
  input_label_cols=['total_spent'],
  DATA_SPLIT_METHOD='AUTO_SPLIT'
) AS
SELECT
  recency_days,
  transaction_count,
  avg_order_value,
  unique_categories,
  total_spent
FROM `project.dataset.customer_features`
WHERE total_spent IS NOT NULL;

-- Evaluate model performance
SELECT * FROM ML.EVALUATE(
  MODEL `project.dataset.clv_prediction_model`
);

-- Make predictions for all customers
CREATE OR REPLACE TABLE `project.dataset.customer_clv_predictions` AS
SELECT
  customer_id,
  total_spent as actual_clv,
  predicted_total_spent as predicted_clv,
  CASE 
    WHEN predicted_total_spent > 10000 THEN 'VIP'
    WHEN predicted_total_spent > 5000 THEN 'High Value'
    WHEN predicted_total_spent > 1000 THEN 'Medium Value'
    ELSE 'Low Value'
  END as customer_tier
FROM ML.PREDICT(
  MODEL `project.dataset.clv_prediction_model`,
  TABLE `project.dataset.customer_features`
);

-- Create logistic regression model for churn prediction
CREATE OR REPLACE MODEL `project.dataset.churn_prediction_model`
OPTIONS(
  model_type='logistic_reg',
  input_label_cols=['churned'],
  MAX_ITERATIONS=50
) AS
SELECT
  recency_days,
  transaction_count,
  avg_order_value,
  unique_categories,
  churned
FROM `project.dataset.customer_features`;

-- Predict churn probabilities
CREATE OR REPLACE TABLE `project.dataset.customer_churn_risk` AS
SELECT
  customer_id,
  total_spent,
  predicted_churn_prob,
  CASE 
    WHEN predicted_churn_prob > 0.7 THEN 'High Risk'
    WHEN predicted_churn_prob > 0.4 THEN 'Medium Risk'
    ELSE 'Low Risk'
  END as churn_risk_category
FROM ML.PREDICT(
  MODEL `project.dataset.churn_prediction_model`,
  TABLE `project.dataset.customer_features`
);'''
        },
        {
            'instruction': 'Write BigQuery SQL using advanced window functions, GENERATE_ARRAY, UNNEST, and TABLESAMPLE for complex data analysis and sampling.',
            'code': '''-- Advanced BigQuery analytics with window functions and array operations

-- Generate date series and analyze patterns
WITH date_series AS (
  SELECT 
    date_value,
    EXTRACT(DAYOFWEEK FROM date_value) as day_of_week
  FROM UNNEST(
    GENERATE_DATE_ARRAY(
      DATE_SUB(CURRENT_DATE(), INTERVAL 365 DAY),
      CURRENT_DATE(),
      INTERVAL 1 DAY
    )
  ) as date_value
),

-- Sample transactions using TABLESAMPLE
sampled_transactions AS (
  SELECT *
  FROM `project.dataset.transactions`
  TABLESAMPLE SYSTEM (10 PERCENT)
  WHERE transaction_date >= DATE_SUB(CURRENT_DATE(), INTERVAL 90 DAY)
),

-- Customer behavior with window functions
customer_behavior AS (
  SELECT
    customer_id,
    transaction_date,
    transaction_amount,
    -- Running totals
    SUM(transaction_amount) OVER (
      PARTITION BY customer_id 
      ORDER BY transaction_date 
      ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) as cumulative_spend,
    -- Moving averages
    AVG(transaction_amount) OVER (
      PARTITION BY customer_id 
      ORDER BY transaction_date 
      ROWS BETWEEN 6 PRECEDING AND CURRENT ROW
    ) as moving_avg_7d,
    -- Rank transactions
    ROW_NUMBER() OVER (
      PARTITION BY customer_id 
      ORDER BY transaction_date
    ) as transaction_number
  FROM sampled_transactions
),

-- Sessionization using time gaps
sessions AS (
  SELECT
    *,
    SUM(session_start) OVER (
      PARTITION BY customer_id 
      ORDER BY transaction_date
    ) as session_id
  FROM (
    SELECT
      *,
      CASE 
        WHEN DATE_DIFF(
          transaction_date,
          LAG(transaction_date) OVER (
            PARTITION BY customer_id 
            ORDER BY transaction_date
          ),
          DAY
        ) > 7 OR LAG(transaction_date) OVER (
          PARTITION BY customer_id 
          ORDER BY transaction_date
        ) IS NULL
        THEN 1 
        ELSE 0 
      END as session_start
    FROM customer_behavior
  )
),

-- Session aggregations
session_metrics AS (
  SELECT
    customer_id,
    session_id,
    MIN(transaction_date) as session_start,
    MAX(transaction_date) as session_end,
    COUNT(*) as transactions_in_session,
    SUM(transaction_amount) as session_value
  FROM sessions
  GROUP BY customer_id, session_id
)

-- Final comprehensive report
SELECT
  COUNT(DISTINCT customer_id) as total_customers,
  COUNT(*) as total_transactions,
  SUM(transaction_amount) as total_revenue,
  AVG(transaction_amount) as avg_transaction_value,
  APPROX_QUANTILES(transaction_amount, 100)[OFFSET(50)] as median_transaction,
  AVG(transactions_in_session) as avg_session_length,
  AVG(session_value) as avg_session_value
FROM customer_behavior

UNION ALL

SELECT
  NULL, NULL, NULL, NULL, NULL,
  AVG(transactions_in_session),
  AVG(session_value)
FROM session_metrics;

-- Generate array of percentiles for distribution analysis
SELECT
  APPROX_QUANTILES(transaction_amount, 100) as percentiles,
  APPROX_QUANTILES(transaction_amount, 100)[OFFSET(25)] as p25,
  APPROX_QUANTILES(transaction_amount, 100)[OFFSET(50)] as p50,
  APPROX_QUANTILES(transaction_amount, 100)[OFFSET(75)] as p75,
  APPROX_QUANTILES(transaction_amount, 100)[OFFSET(90)] as p90,
  APPROX_QUANTILES(transaction_amount, 100)[OFFSET(95)] as p95,
  APPROX_QUANTILES(transaction_amount, 100)[OFFSET(99)] as p99
FROM sampled_transactions;

-- Bucket transactions using WIDTH_BUCKET
SELECT
  WIDTH_BUCKET(transaction_amount, 0, 1000, 10) as amount_bucket,
  COUNT(*) as transaction_count,
  SUM(transaction_amount) as total_amount,
  AVG(transaction_amount) as avg_amount
FROM sampled_transactions
GROUP BY amount_bucket
ORDER BY amount_bucket;'''
        }
    ]
    
    for sample in samples:
        collector.add_sample(sample['instruction'], sample['code'], 'sql_bigquery')

def main():
    """Generate diverse samples across all buckets."""
    print("="*60)
    print("Generating Diverse Code Samples")
    print("="*60)
    
    collector = CodeCollector()
    
    print("\n1. Generating Python pandas samples...")
    generate_python_pandas_samples(collector)
    
    print("2. Generating Python other samples...")
    generate_python_other_samples(collector)
    
    print("3. Generating R tidyverse samples...")
    generate_r_tidyverse_samples(collector)
    
    print("4. Generating SQL PostgreSQL samples...")
    generate_sql_postgresql_samples(collector)
    
    print("5. Generating SQL BigQuery samples...")
    generate_sql_bigquery_samples(collector)
    
    collector.close()
    
    print("\n" + "="*60)
    print("Generation Complete!")
    print("="*60)
    print(f"\nTotal samples: {collector.stats.total_samples}")
    print(f"\nPer bucket:")
    for bucket, count in collector.stats.per_bucket.items():
        target = BUCKETS[bucket]['target_n']
        pct = (count / target * 100) if target > 0 else 0
        print(f"  {bucket:20s}: {count:4d}/{target:4d} ({pct:5.1f}%)")
    
    print(f"\nFiles:")
    print("  - dataset/train.jsonl")
    print("  - dataset/validation.jsonl")
    print("  - dataset/collection_log.json")

if __name__ == '__main__':
    main()