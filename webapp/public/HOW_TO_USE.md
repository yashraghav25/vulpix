# Vulpix Operational Manual: Advanced Data Intelligence & Synthesis

Welcome to the definitive guide for **Vulpix**, the world's most advanced AI-enabled data science orchestration platform. This manual is designed for senior data scientists and engineers looking to leverage our 17 microservices to generate production-ready datasets in minutes.

---

## 🏗️ 1. Orchestration & Core Architecture

Vulpix operates on a "Thinking-Agent" architecture. When you submit a prompt, the **Orchestrator** (the "Brain") consults our internal library of **Workflow Blueprints** to determine the optimal toolchain for your specific data challenge.

### Core Services
- **Orchestrator**: Interprets natural language, plans multi-step pipelines, and handles state across workers.
- **Data Service**: Manages high-performance storage on Google Cloud Storage (GCS) with robust lineage tracking.
- **Codebox**: A secure, isolated sandbox for executing exact Python arithmetic and string manipulations (e.g., date parsing, tax calculations).

---

## 🔒 2. Data Governance & Security (PII)

Vulpix prioritizes data sovereignty. In an era of strict compliance (GDPR/HIPAA), our security layer is non-negotiable.

- **PII Detector**: Scans your datasets for over 50 types of Personal Identifiable Information (Names, SSNs, PAN cards, Emails).
- **PII Sanitizer**: Automatically redacts or hashes sensitive columns, ensuring your downstream models are trained on anonymous data without losing predictive signal.
- **Privacy Evaluator**: Runs re-identification attacks on synthetic data to ensure that no "real" records have leaked into the synthetic output.

---

## 🧹 3. Data Integrity & Preprocessing

Clean data is the foundation of production-ready intelligence.

- **Imputer Service**: Goes beyond simple mean/median. It uses KNN and iterative algorithms to fill gaps in your data based on multi-column correlations.
- **Outlier Detector**: Identifies anomalies using Z-scores and Isolation Forests. You can choose to "flag" or "drop" these values to prevent model skew.
- **Balancing Service**: Crucial for fraud detection and medical diagnosis. It corrects class imbalances (e.g., 99% 'Safe' vs 1% 'Fraud') so your models don't ignore the minority class.

---

## 🧬 4. Advanced Synthesis & Generation

Vulpix is powered by **Genuity**, our proprietary synthetic data library.

- **Generator Service**: Uses **TVAE** and **CTGAN** architectures to learn the "DNA" of your data and produce look-alike records that preserve the original statistical distribution and correlations.
- **Row Extension**: Efficiently grows your dataset size by generating additional rows that append seamlessly to your existing schema.
- **Synthetic Quality Evaluator**: Provides a "Fidelity Score" comparing the real vs. synthetic data across means, variances, and correlation matrices.

---

## 📊 5. Analytics & Exploratory Intelligence

Transform raw numbers into actionable narratives.

- **EDA Service**: Runs comprehensive statistical tests, hypothesis testing (T-tests, Chi-square), and produces complete data profiles.
- **Visualization Service**: Automatically selects the best chart type (Heatmaps, Histograms, Boxplots) to reveal your data's hidden patterns.
- **Insights Service**: An LLM-driven layer that provides "Senior Stakeholder" summaries in markdown, highlighting key business takeaways and anomalies.

---

## 🔧 6. Specialized Utility Services

- **SQL Service**: Queries your data using natural language. Perfect for filtering ("Only show orders from Assam") and complex aggregations.
- **Column LLM Adder**: Creates "Creative" columns (e.g., Sentiment analysis, marketing descriptions, or category labeling) using LLM reasoning.
- **Join Service**: Merges fragmented datasets on common keys (e.g., joining `Customer_ID` across Demo and Transaction files).
- **Modeling Service**: Trains high-performance XGBoost, LightGBM, or Random Forest models and provides a detailed `model_id` for downstream inference.

---

## 🏆 Best Practices for Expertise

### **The "Safe-Link" Strategy**
Always start with PII detection before synthesis.
> *Prompt: "Detect PII in my patient file, sanitize it, then generate 5000 synthetic rows."*

### **The "Refined Training" Strategy**
Clean and balance your data before training to ensure maximum accuracy.
> *Prompt: "Impute missing grades, remove outliers in 'Age', balance 'Admissions', and train a classifier."*

### **The "SQL-First" Strategy**
Save tokens and improve fidelity by filtering your data before running heavy analytics.
> *Prompt: "Query only 'Active' users from this CSV, then visualize their monthly spend."*

---


---

*Vulpix: Redefining the intersection of AI and Data Science. Built for production. Built for you.*
