#  Vulpix Advanced Operational Manual 

Welcome to the definitive guide for **Vulpix**, the world's most advanced AI-enabled data science orchestration platform. This manual is designed for data scientists, engineers, and analysts looking to leverage our microservices to generate production-ready datasets, train machine learning models, and analyze data purely through natural language.

Vulpix operates on a **"Thinking-Agent" architecture**. When you submit a prompt, the **Orchestrator** dynamically chains together specialized sub-agents based on your explicit and implicit needs. This manual details the exact capabilities of Vulpix, best practices for prompting, and real syntax drawn directly from our internal workflow blueprints.

---

##  1. Core Toolchain & Capabilities

Vulpix is composed of a vast array of specialized microservices designed to tackle every stage of the data lifecycle.

###  Data Exploration & Profiling
- **Dataset Profiling (`profile_dataset`)**: Requests comprehensive statistical profiling, column typing, correlation matrices, and missing value ratios.
- **Exploratory Data Analysis (`analyze_dataset_eda`)**: Conducts deep dive analyses including hypothesis testing (T-tests, Chi-square), distribution checks, and validity assessments.
- **Data Visualization (`visualize_dataset`)**: Automatically selects the best charts (Histograms, Boxplots, Heatmaps) based on the column distributions and user requests.

###  Data Cleaning & Enrichment
- **Missing Value Imputation (`impute_missing`)**: Intelligently fills missing values (NaNs, blanks) using contextual strategies rather than brute-force medians.
- **Outlier Detection (`detect_outliers`)**: Identifies anomalous and mathematically unusual data points via Z-scores and Isolation Forests.
- **Natural Language SQL (`query_dataset_sql`)**: Filters, aggregates, and segments your datasets directly using DuckDB. E.g., *"How many orders were placed by customers from Assam in the last 30 days?"*
- **Data Joining (`join_datasets`)**: Merges fragmented datasets on common shared keys (e.g. `supplier_code` or `customer_id`).

###  Feature Engineering
- **Codebox Processing (`process_codebox`)**: Safely executes exact Python mathematical arithmetic, string splitting, and date parsing. Use this for tasks like calculating taxes, parsing ages from birthdates, or splitting full names.
- **LLM Pattern Recognition (`add_column_with_llm`)**: Employs Large Language Models to read text and assign categorical labels or summaries. Perfect for creating `review_summary` or `sentiment_score` columns from free-form text.

###  Synthetic Data & Privacy Engineering
- **Synthetic Data Generation (`generate_synthetic_data`)**: Creates brand new, statistically identical datasets mapping the distribution of your real records without exposing private records.
- **Dataset Extension (`extend_dataset`)**: Appends additional mock rows to the bottom of an existing dataset.
- **PII Detection (`detect_pii`)**: Read-only scanning of data to flag columns with Personal Identifiable Information (Names, PAN, SSNs, Address).
- **PII Sanitization (`sanitize_pii`)**: Irreversibly hashes, drops, or redacts sensitive columns before downstream processing.
- **Privacy Evaluation (`evaluate_privacy`)**: Runs simulated re-identification attacks to calculate privacy vulnerability risks on synthetic data.
- **Synthetic Quality Evaluation (`evaluate_synthetic_quality`)**: Verifies the statistical fidelity and correlation retention of synthetic output compared to real datasets.

### Machine Learning & Intelligence
- **Dataset Balancing (`balance_dataset`)**: Essential for skewed classes (e.g. Fraud, Rare Diseases). Oversamples or undersamples the target class before model training.
- **Model Training (`train_prediction_model`)**: Auto-detects classification or regression tasks, trains bleeding-edge algorithms (XGBoost, Random Forest), and evaluates performance.
- **Model Inference (`predict_with_model`)**: Allows applying a previously trained `model_id` (e.g. `churn_xgb_42`) to new batches of data.
- **Automated Business Insights (`generate_dataset_insights`)**: Synthesizes the output of EDA, Profiling, or Model tests into a cohesive, executive-style markdown summary.

---

##  2. How to Prompt Vulpix Effectively

Vulpix is incredibly smart at chaining commands. You can ask for a 5-step data engineering pipeline in a single sentence. 

### The Syntax of Success
To get the most out of Vulpix, use **explicit multi-step requests**:
1. State your **filtering** or **cleaning** requirements first.
2. State your **engineering** or **sanitization** requirements second.
3. State your **modeling** or **generation** goals last.

---

## 3. Proven Prompt Blueprints

We have mapped out the most successful and complex workflows you can trigger in Vulpix. Copy and paste the styles below to achieve immediate results.

###  Pipeline A: Healthcare & Finance PII-Safe Generation
Whenever you are dealing with medical data, financial data, or HR records, you must instruct Vulpix to manage PII before generating data or training models.

> **Prompt:** *"My clinical trial dataset contains patient full names, dates of birth, and diagnoses. Sanitize the PII first, then generate 8000 synthetic rows that match the patient distribution."*  
> **What Vulpix Does:**  
> 1. `sanitize_pii` (Anonymizes the original data)  
> 2. `generate_synthetic_data` (Uses the safe version to train generative models and spawn 8000 rows)

> **Prompt:** *"The loan applications contain applicant names, PAN cards, and addresses. Sanitize the PII, then train an XGBoost model to predict default risk."*  
> **What Vulpix Does:**  
> 1. `sanitize_pii`  
> 2. `train_prediction_model`

###  Pipeline B: The Complete Data Science Workflow
You can have Vulpix clean, balance, and model messy datasets in a single breath.

> **Prompt:** *"Fix my messy HR attrition data: impute the missing manager names, parse the hire_date to calculate tenure_months as a new column, balance the imbalanced 'left_company' column, and then train a predictive model."*  
> **What Vulpix Does:**  
> 1. `impute_missing` (Fills NaNs)  
> 2. `process_codebox` (Calculates date math precisely)  
> 3. `balance_dataset` (Fixes target class imbalances via SMOTE/sampling)  
> 4. `train_prediction_model` (Trains the final classifier)

###  Pipeline C: Deep Executive Insights
Need a presentation ready in 5 minutes? Combine profiling, EDA, visualization, and LLM text generation.

> **Prompt:** *"Profile my entire e-commerce dataset, run full EDA with a correlation matrix, generate business insight takeaways in markdown, and visualize the top 5 product categories by revenue."*  
> **What Vulpix Does:**  
> 1. `profile_dataset`  
> 2. `analyze_dataset_eda`  
> 3. `generate_dataset_insights`  
> 4. `visualize_dataset`

###  Pipeline D: Feature Engineering (Code vs. LLM)

**For Math & Dates (Strict Codebox):**
> **Prompt:** *"Calculate total_cost for every row by multiplying unit_price by quantity, and then adding the shipping_fee."*  
> **What Vulpix Does:** Uses the isolated Python `process_codebox` for exact numeric evaluation.

**For Text & Categorization (LLM Semantic Reasoning):**
> **Prompt:** *"Add a new column called 'risk_category' using an LLM to generate 'low/medium/high' labels based on reading the raw transaction description text."*  
> **What Vulpix Does:** Uses `add_column_with_llm` to process rows sequentially using an LLM's understanding of language without brittle regex.

---

##  4. Advanced Operational Scenarios

Here are some esoteric but highly powerful operations available in Vulpix:

**Scenario: Evaluating Generative Fidelity**  
> *"Could you evaluate the statistical quality of my synthetic retail transactions dataset against the original real data to prove its fidelity?"*  
> Vulpix will invoke `evaluate_synthetic_quality` to output distribution distances.

**Scenario: Model Inference on New Batches**  
> *"I have model_id 'titanic_rf_99' from yesterday. Now run predictions on these 50 new passenger records I just uploaded."*  
> Vulpix will invoke `predict_with_model`, prep the new records through the exact same scaling pipeline used during `titanic_rf_99`'s training, and return predictions.

**Scenario: Privacy Impact Assessments**  
> *"Assess privacy risks like re-identification attacks on the synthetic credit card data I just created."*  
> Vulpix will invoke `evaluate_privacy` to measure distance-to-closest-record (DCR) and vulnerability metrics.

---

##  5. Final Checklist Before Submission

1. **Be specific about columns**: If you want a column balanced, name it (*"balance the 'Survived' column"*).
2. **Be specific about math**: Give the exact formula for derived columns (*"tax = price * 0.18"*).
3. **Be specific about order**: Use sequential language like *"First... then... next... finally..."*. Vulpix's orchestrator is highly responsive to temporal structuring.
4. **Distinguish text generation from math**: Request LLMs for reading text and creating summaries; request codebox for arithmetic.

*Start conversing with Vulpix now to unlock the full potential of AI-orchestrated data science.*
