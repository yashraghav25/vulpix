# Genuity Technical Documentation

## Table of Contents

1. [Introduction](#introduction)
2. [License Activation](#license-activation)
3. [Data Preprocessing](#data-preprocessing)
4. [Data Postprocessing](#data-postprocessing)
5. [Copula-Based Generation](#copula-based-generation)
6. [CTGAN](#ctgan)
7. [TVAE](#tvae)
8. [TabuDiff](#tabudiff)
9. [Masked Predictor](#masked-predictor)
10. [Differential Privacy](#differential-privacy)
11. [Evaluation Framework](#evaluation-framework)
12. [Utilities](#utilities)

---

## Introduction

Genuity is a comprehensive synthetic data generation library that provides multiple algorithms for creating high-quality synthetic tabular data. The library supports various generative models including Copulas, CTGAN, TVAE, TabuDiff, and Masked Predictor, along with comprehensive preprocessing, postprocessing, and evaluation capabilities.

### Library Structure

```python
import genuity
genuity.activate_license("PASTE_LICENSE_KEY")
```

All functionality is protected by license activation, ensuring secure access to the library features.

---

## License Activation

### `genuity.activate_license(license_string: str) -> dict`

**Function Signature & Purpose**

Activates the Genuity library installation using a cryptographically signed license key. This function must be called before using any library features.

**Mathematical Foundation**

The license activation system uses **Ed25519 digital signatures** for cryptographic verification:

- **Ed25519** is a modern elliptic curve signature scheme based on the Ed25519 curve (Curve25519)
- Signature verification uses the formula: `Verify(signature, message, public_key)`
- The public key is embedded in the library, while the private key remains only on the license server
- License payload contains: `{exp: expiration_timestamp, ...}`

**Technical Implementation Details**

1. **License Format Parsing**:
   - Supports two formats:
     - JWT-like: `payload.signature` (two base64url-encoded parts)
     - Wrapped JSON: Single base64-encoded JSON with `{"payload": "...", "signature": "..."}`

2. **Signature Verification**:
   ```python
   public_key.verify(signature_bytes, payload_bytes)
   ```

3. **Expiration Check**:
   ```python
   if payload.get("exp", 0) < time.time():
       raise ValueError("License expired")
   ```

4. **Cache Creation**:
   - Creates `~/.genuity/cache` directory
   - Stores salted hash of payload: `SHA256(JSON.dumps(payload, sort_keys=True) + salt)`
   - Stores expiration timestamp for offline validation

**Parameters**

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `license_string` | `str` | Required | The license key string received from purchase portal |

**Returns**

- **Type**: `dict`
- **Structure**: License payload dictionary containing:
  - `exp` or `expires_at`: Expiration timestamp
  - Other metadata fields

**Examples**

```python
# Basic usage
import genuity
payload = genuity.activate_license("eyJleHAiOjE3MDAwMDAwMDB9.signature...")
print(f"License expires at: {payload['exp']}")

# Check activation status
if genuity.check_activation():
    print("License is active")
```

**Mathematical Example**

Given a license string:
```
eyJleHAiOjE3MDAwMDAwMDB9.abc123def456...
```

1. Split by `.` → `["eyJleHAiOjE3MDAwMDAwMDB9", "abc123def456..."]`
2. Base64 decode payload → `{"exp": 1700000000}`
3. Base64 decode signature → `[0x12, 0x34, ...]`
4. Verify signature: `Ed25519.verify(signature, payload_bytes, public_key)`
5. Check expiration: `1700000000 > current_time`
6. Create cache hash: `SHA256('{"exp":1700000000}' + 'GENUITY_SALT_v1')`

**Edge Cases & Warnings**

- **Invalid Format**: Raises `ValueError` if license format is unrecognized
- **Invalid Signature**: Raises `ValueError` if signature verification fails
- **Expired License**: Raises `ValueError` if `exp < current_time`
- **Missing Cryptography**: Raises `ImportError` if `cryptography` package not installed
- **Best Practice**: Store license keys securely, never commit to version control

**Related Functions**

- `genuity.check_activation()`: Checks if valid activation cache exists

---

### `genuity.check_activation() -> bool`

**Function Signature & Purpose**

Checks if a valid license activation cache exists and is not expired.

**Technical Implementation**

1. Reads `~/.genuity/cache` file
2. Parses JSON: `{"payload_hash": "...", "expires_at": timestamp}`
3. Checks: `expires_at > current_time`

**Returns**

- **Type**: `bool`
- `True`: Valid activation cache present and not expired
- `False`: No cache or expired

**Examples**

```python
if not genuity.check_activation():
    genuity.activate_license("YOUR_LICENSE_KEY")
```

---

## Data Preprocessing

### `genuity.TabularPreprocessor`

**Class Overview**

Advanced tabular data preprocessor that handles:
- Column classification (continuous, categorical, binary, datetime, text)
- Missing value imputation
- Categorical encoding (multiple strategies)
- Feature scaling
- PCA dimensionality reduction
- Outlier detection

---

### `TabularPreprocessor.__init__()`

**Function Signature**

```python
def __init__(
    self,
    cardinality_ratio_threshold: int = 100000,
    outlier_iqr_multiplier: float = 1.5,
    text_length_threshold: int = 100,
    max_char_threshold: int = 500,
    n_pca_components: int = None,
    scaler_type: str = "standard",
    imputation_strategy: str = "auto",
    encoding_strategy: str = "onehot",
    handle_datetime: bool = True,
    random_state: int = 42,
    verbose: bool = True,
)
```

**Mathematical Foundation**

**Column Classification**:
- For column $j$ with $n$ unique values:
  - If $n \leq 2$: Binary
  - If $n \geq \frac{N}{\text{cardinality\_ratio\_threshold}}$: Continuous
  - Otherwise: Categorical

**Outlier Detection (IQR Method)**:
- $Q_1 = \text{percentile}(data, 25)$
- $Q_3 = \text{percentile}(data, 75)$
- $IQR = Q_3 - Q_1$
- Lower bound: $Q_1 - k \cdot IQR$
- Upper bound: $Q_3 + k \cdot IQR$
- Where $k = \text{outlier\_iqr\_multiplier}$ (default 1.5)

**PCA Transformation**:
- Principal Component Analysis: $Y = XW$
- Where $W$ contains eigenvectors of covariance matrix $\Sigma = \frac{1}{n-1}X^T X$
- Explained variance: $\lambda_i / \sum \lambda_i$

**Parameters**

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `cardinality_ratio_threshold` | `int` | `100000` | Threshold for continuous vs categorical classification |
| `outlier_iqr_multiplier` | `float` | `1.5` | IQR multiplier for outlier bounds |
| `text_length_threshold` | `int` | `100` | Average character threshold for text detection |
| `max_char_threshold` | `int` | `500` | Maximum character threshold for long text |
| `n_pca_components` | `int` | `None` | Number of PCA components (auto: max(1, n_cont/5)) |
| `scaler_type` | `str` | `"standard"` | Scaling method: `"standard"`, `"minmax"`, `"robust"`, `"maxabs"`, or `None` |
| `imputation_strategy` | `str` | `"auto"` | Imputation: `"auto"`, `"mean"`, `"median"`, `"mode"`, `"ml"` |
| `encoding_strategy` | `str` | `"onehot"` | Encoding: `"onehot"`, `"label"`, `"binary"`, `"hash"`, `"frequency"`, `"target"`, or `None` |
| `handle_datetime` | `bool` | `True` | Extract datetime features |
| `random_state` | `int` | `42` | Random seed |
| `verbose` | `bool` | `True` | Print progress |

**Returns**

Initialized `TabularPreprocessor` instance.

**Examples**

```python
# Basic usage
preprocessor = genuity.TabularPreprocessor()
result = preprocessor.fit_transform(df)

# Advanced configuration
preprocessor = genuity.TabularPreprocessor(
    scaler_type="robust",
    encoding_strategy="target",
    n_pca_components=10,
    imputation_strategy="ml"
)
```

---

### `TabularPreprocessor.fit_transform(df: pd.DataFrame) -> dict`

**Function Signature**

```python
def fit_transform(self, df: pd.DataFrame) -> dict
```

**Mathematical Foundation**

**Pipeline Steps**:

1. **Datetime Processing**: Extract features from datetime columns
   - Year: $y = \text{year}(t)$
   - Month: $m = \text{month}(t)$
   - Day: $d = \text{day}(t)$
   - Day of week: $dow = \text{dayofweek}(t)$

2. **Missing Value Imputation**:
   - **Mean**: $\bar{x} = \frac{1}{n}\sum_{i=1}^n x_i$
   - **Median**: $\text{median}(x) = x_{(\lceil n/2 \rceil)}$
   - **Mode**: $\text{mode}(x) = \arg\max_{v} \text{count}(x_i = v)$
   - **ML-based**: Train RandomForest to predict missing values

3. **Scaling**:
   - **Standard**: $z = \frac{x - \mu}{\sigma}$
   - **MinMax**: $z = \frac{x - x_{\min}}{x_{\max} - x_{\min}}$
   - **Robust**: $z = \frac{x - \text{median}(x)}{\text{IQR}(x)}$

4. **One-Hot Encoding**:
   - For categorical value $c$ with $k$ classes:
     - Create vector $v \in \{0,1\}^k$ where $v_i = 1$ if $c = i$, else $0$

5. **PCA**:
   - Compute covariance: $\Sigma = \frac{1}{n-1}(X - \bar{X})^T(X - \bar{X})$
   - Eigendecomposition: $\Sigma = W \Lambda W^T$
   - Transform: $Y = XW_k$ (top $k$ components)

**Technical Implementation**

1. **Input Validation**:
   - Check for `None` or empty DataFrame
   - Check for infinite values
   - Drop all-null columns

2. **Column Classification**:
   ```python
   for col in df.columns:
       nunique = df[col].nunique()
       if nunique <= 2:
           binary_cols.append(col)
       elif nunique >= cutoff:
           continuous_cols.append(col)
       else:
           categorical_cols.append(col)
   ```

3. **Missing Value Handling**:
   - For each column with missing values:
     - Apply imputation strategy
     - Store imputation value/model

4. **Encoding**:
   - Transform categorical columns based on strategy
   - Store encoder for inverse transformation

5. **Scaling**:
   - Fit scaler on continuous columns
   - Transform data

6. **PCA**:
   - Fit PCA on scaled continuous columns
   - Transform to lower-dimensional space

**Parameters**

| Parameter | Type | Description |
|-----------|------|-------------|
| `df` | `pd.DataFrame` | Input DataFrame to preprocess |

**Returns**

- **Type**: `dict`
- **Structure**:
  ```python
  {
      "continuous": pd.DataFrame,      # Scaled continuous columns
      "categorical": pd.DataFrame,     # Encoded categorical columns
      "binary": pd.DataFrame,          # Binary columns
      "outlier_flags": pd.DataFrame,   # Outlier indicator columns
      "pca_features": pd.DataFrame,    # PCA components
      "preprocessed": pd.DataFrame     # Combined preprocessed data
  }
  ```

**Examples**

```python
# Basic usage
preprocessor = genuity.TabularPreprocessor()
result = preprocessor.fit_transform(df)

# Access preprocessed data
preprocessed_df = result["preprocessed"]
continuous_data = result["continuous"]
categorical_data = result["categorical"]

# Get column information
info = preprocessor.get_column_info()
print(f"Continuous columns: {info['continuous_columns']}")
print(f"Categorical columns: {info['categorical_columns']}")
```

**Mathematical Example**

Given DataFrame:
```
   age  income  category
0   25   50000     A
1   30   60000     B
2   NaN   55000     A
```

1. **Imputation** (mean strategy):
   - `age`: mean = 27.5 → fill NaN with 27.5

2. **Scaling** (standard):
   - `age`: mean=27.5, std=2.5 → z-scores
   - `income`: mean=55000, std=4082 → z-scores

3. **Encoding** (onehot):
   - `category`: A → [1,0], B → [0,1]

**Edge Cases & Warnings**

- **Empty DataFrame**: Raises `ValueError`
- **All-Null Columns**: Automatically dropped with warning
- **Infinite Values**: Raises `ValueError` (must be handled before preprocessing)
- **High Cardinality**: Columns with >100k unique values treated as continuous
- **Memory**: Large datasets may require chunking for ML imputation

**Related Functions**

- `TabularPreprocessor.save_preprocessor()`: Save fitted preprocessor
- `TabularPreprocessor.load_preprocessor()`: Load saved preprocessor
- `TabularPostprocessor`: Inverse transform preprocessed data

---

### `TabularPreprocessor.save_preprocessor(filepath: str)`

**Function Signature**

```python
def save_preprocessor(self, filepath: str)
```

**Purpose**

Saves the fitted preprocessor state to disk for later use.

**Technical Implementation**

Saves dictionary containing:
- Configuration parameters
- Fitted transformers (scaler, encoder, PCA, imputers)
- Column classifications
- Outlier bounds

**Parameters**

| Parameter | Type | Description |
|-----------|------|-------------|
| `filepath` | `str` | Path to save preprocessor (`.joblib` format) |

**Examples**

```python
preprocessor.fit_transform(df)
preprocessor.save_preprocessor("preprocessor.joblib")
```

---

### `TabularPreprocessor.load_preprocessor(filepath: str) -> TabularPreprocessor`

**Function Signature**

```python
@classmethod
def load_preprocessor(cls, filepath: str) -> TabularPreprocessor
```

**Purpose**

Loads a previously saved preprocessor.

**Examples**

```python
preprocessor = genuity.TabularPreprocessor.load_preprocessor("preprocessor.joblib")
```

---

## Data Postprocessing

### `genuity.TabularPostprocessor`

**Class Overview**

Postprocessor that works with `TabularPreprocessor` to:
- Inverse transform preprocessed data back to original feature space
- Transform new raw data using fitted preprocessor
- Reconstruct original column structure

---

### `TabularPostprocessor.__init__()`

**Function Signature**

```python
def __init__(
    self,
    preprocessor_path: str = None,
    preprocessor_object: TabularPreprocessor = None,
    verbose: bool = True
)
```

**Mathematical Foundation**

The postprocessor performs **inverse transformations**:

1. **Inverse Scaling**:
   - Standard: $x = z \cdot \sigma + \mu$
   - MinMax: $x = z \cdot (x_{\max} - x_{\min}) + x_{\min}$

2. **Inverse PCA**:
   - $X = YW_k^T$ (reconstruct from PCA components)

3. **Inverse Encoding**:
   - One-hot: $\arg\max(v)$ to get categorical label
   - Ordinal/Label: Direct mapping via encoder

**Parameters**

| Parameter | Type | Description |
|-----------|------|-------------|
| `preprocessor_path` | `str` | Path to saved preprocessor (`.joblib`) |
| `preprocessor_object` | `TabularPreprocessor` | Fitted preprocessor object |
| `verbose` | `bool` | Print progress messages |

**Returns**

Initialized `TabularPostprocessor` instance.

**Examples**

```python
# From saved preprocessor
postprocessor = genuity.TabularPostprocessor(
    preprocessor_path="preprocessor.joblib"
)

# From preprocessor object
postprocessor = genuity.TabularPostprocessor(
    preprocessor_object=preprocessor
)
```

---

### `TabularPostprocessor.inverse_transform_modified_data(modified_df: pd.DataFrame) -> pd.DataFrame`

**Function Signature**

```python
def inverse_transform_modified_data(self, modified_df: pd.DataFrame) -> pd.DataFrame
```

**Purpose**

Transforms modified preprocessed data back to original feature space.

**Technical Implementation**

1. **Inverse Scale Continuous Columns**:
   ```python
   inv = scaler.inverse_transform(modified_df[continuous_cols])
   ```

2. **Inverse PCA**:
   ```python
   inv = pca.inverse_transform(modified_df[pca_cols])
   ```

3. **Inverse Encode Categoricals**:
   - One-hot: `encoder.inverse_transform(onehot_data)`
   - Ordinal/Label: `encoder.inverse_transform(ordinal_data)`

4. **Restore Binary Columns**: Copy as-is

**Parameters**

| Parameter | Type | Description |
|-----------|------|-------------|
| `modified_df` | `pd.DataFrame` | Modified preprocessed DataFrame |

**Returns**

- **Type**: `pd.DataFrame`
- Reconstructed DataFrame in original feature space

**Examples**

```python
# After generating synthetic data
synthetic_preprocessed = model.generate(n_samples)
synthetic_df = pd.DataFrame(synthetic_preprocessed, columns=feature_names)

# Inverse transform
original_space_df = postprocessor.inverse_transform_modified_data(synthetic_df)
```

**Edge Cases & Warnings**

- **Non-Invertible Encodings**: `binary`, `hash`, `frequency`, `target` encodings cannot be perfectly inverted
- **Missing Columns**: Missing columns in modified_df are filled with zeros (for one-hot) or skipped
- **Column Order**: Ensure column order matches preprocessor output

---

### `TabularPostprocessor.transform_new_data(df: pd.DataFrame) -> dict`

**Function Signature**

```python
def transform_new_data(self, df: pd.DataFrame) -> dict
```

**Purpose**

Transforms new raw data using the fitted preprocessor (same transformations as `fit_transform`).

**Returns**

- **Type**: `dict`
- Same structure as `TabularPreprocessor.fit_transform()`

**Examples**

```python
# Transform new data
new_result = postprocessor.transform_new_data(new_df)
```

---

## Copula-Based Generation

### `genuity.CopulaAPI`

**Class Overview**

High-level API for Gaussian Copula-based synthetic data generation. Copulas model the dependence structure between variables separately from their marginal distributions.

---

### `CopulaAPI.__init__()`

**Function Signature**

```python
def __init__(self, model_type: str = "basic", verbose: bool = True)
```

**Parameters**

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `model_type` | `str` | `"basic"` | Model type (`"basic"`, `"premium"`) |
| `verbose` | `bool` | `True` | Print progress |

---

### `CopulaAPI.fit()`

**Function Signature**

```python
def fit(
    self,
    data: np.ndarray,
    continuous_cols: List[int],
    categorical_cols: List[int],
    **kwargs
) -> dict
```

**Mathematical Foundation**

**Gaussian Copula Model**:

1. **Sklar's Theorem**:
   $$F(x_1, ..., x_d) = C(F_1(x_1), ..., F_d(x_d))$$
   Where $C$ is the copula and $F_i$ are marginal CDFs.

2. **Marginal Distribution Fitting**:
   - Continuous: Use **Quantile Transformer** to map to uniform [0,1]
   - Categorical: Store empirical distribution $P(X = k)$

3. **Transformation to Normal Space**:
   - Uniform → Normal: $Z = \Phi^{-1}(U)$
   - Where $\Phi$ is standard normal CDF

4. **Copula Fitting**:
   - Estimate correlation matrix $\Sigma$ from transformed normal data
   - Use Graphical Lasso for sparse correlation estimation:
     $$\hat{\Sigma} = \arg\min_{\Sigma \succ 0} \text{tr}(\Sigma^{-1}S) - \log|\Sigma| + \lambda \|\Sigma\|_1$$
   - Fallback to sample correlation: $\hat{\Sigma} = \text{corr}(Z)$

**Technical Implementation**

1. **Fit Marginals**:
   ```python
   for col_idx in continuous_cols:
       transformer = QuantileTransformer(output_distribution='uniform')
       transformer.fit(data[:, col_idx])
   ```

2. **Transform to Uniform**:
   ```python
   uniform_data = transformer.transform(data[:, col_idx])
   ```

3. **Transform to Normal**:
   ```python
   normal_data = norm.ppf(np.clip(uniform_data, 1e-6, 1-1e-6))
   ```

4. **Fit Copula**:
   ```python
   correlation_matrix = GraphicalLasso(alpha=0.01).fit(normal_data).covariance_
   ```

**Parameters**

| Parameter | Type | Description |
|-----------|------|-------------|
| `data` | `np.ndarray` | Input data (n_samples, n_features) |
| `continuous_cols` | `List[int]` | Column indices for continuous variables |
| `categorical_cols` | `List[int]` | Column indices for categorical variables |
| `copula_type` | `str` | Copula type (`"gaussian"`, `"t"`, `"vine"`) |

**Returns**

- **Type**: `dict`
- `{"status": "success"}`

**Examples**

```python
# Prepare data
data = preprocessed_df.values
continuous_cols = [0, 1, 2]
categorical_cols = [3, 4]

# Fit copula model
copula = genuity.CopulaAPI()
copula.fit(data, continuous_cols, categorical_cols)
```

**Mathematical Example**

Given data:
```
age: [25, 30, 35]
income: [50000, 60000, 70000]
category: [0, 1, 0]
```

1. **Marginal Fitting**:
   - `age`: QuantileTransformer → uniform [0.33, 0.67, 1.0]
   - `income`: QuantileTransformer → uniform [0.33, 0.67, 1.0]
   - `category`: Empirical → P(0)=0.67, P(1)=0.33

2. **Normal Transformation**:
   - Uniform → Normal via $\Phi^{-1}$
   - `age`: [0.33, 0.67, 1.0] → [-0.43, 0.43, inf] → clip to [-0.43, 0.43, 2.33]

3. **Correlation Estimation**:
   - Compute correlation matrix from normal-transformed data

**Edge Cases & Warnings**

- **Singular Correlation**: Falls back to identity matrix if correlation matrix is invalid
- **Small Datasets**: May produce unstable correlation estimates
- **High Dimensionality**: Graphical Lasso helps with sparse correlations

---

### `CopulaAPI.generate(n_samples: int) -> np.ndarray`

**Function Signature**

```python
def generate(self, n_samples: int) -> np.ndarray
```

**Mathematical Foundation**

**Generation Process**:

1. **Sample from Multivariate Normal**:
   $$Z \sim \mathcal{N}(0, \Sigma)$$
   Where $\Sigma$ is the fitted correlation matrix.

2. **Transform to Uniform**:
   $$U = \Phi(Z)$$
   Where $\Phi$ is standard normal CDF.

3. **Inverse Marginal Transform**:
   - Continuous: $X = F^{-1}(U)$ via QuantileTransformer
   - Categorical: Sample from empirical distribution using inverse CDF

**Technical Implementation**

```python
# Step 1: Sample from multivariate normal
normal_samples = np.random.multivariate_normal(
    mean=np.zeros(n_features),
    cov=correlation_matrix,
    size=n_samples
)

# Step 2: Transform to uniform
uniform_samples = norm.cdf(normal_samples)

# Step 3: Inverse transform
synthetic_data = inverse_transform(uniform_samples)
```

**Parameters**

| Parameter | Type | Description |
|-----------|------|-------------|
| `n_samples` | `int` | Number of synthetic samples to generate |

**Returns**

- **Type**: `np.ndarray`
- Shape: `(n_samples, n_features)`
- Synthetic data in same format as input

**Examples**

```python
# Generate synthetic data
synthetic = copula.generate(1000)
print(f"Generated {len(synthetic)} samples")
```

**Mathematical Example**

1. Sample: $Z = [0.5, -0.3, 1.2]$ from $\mathcal{N}(0, \Sigma)$
2. Transform: $U = [0.69, 0.38, 0.88]$ via $\Phi(Z)$
3. Inverse:
   - Continuous: $X_1 = F_1^{-1}(0.69) = 28.5$, $X_2 = F_2^{-1}(0.38) = 52000$
   - Categorical: $X_3 = \text{sample}(P, u=0.88) = 0$

**Edge Cases & Warnings**

- **Correlation Issues**: Falls back to independent sampling if correlation matrix fails
- **Boundary Values**: Clips uniform values to [1e-6, 1-1e-6] to avoid numerical issues

---

## CTGAN

### Overview

**Conditional Tabular GAN (CTGAN)** is a generative adversarial network specifically designed for tabular data. It uses:
- Generator: Creates synthetic samples
- Discriminator: Distinguishes real from synthetic
- Conditional training: Handles mixed continuous/categorical data

**Mathematical Foundation**

**GAN Objective**:
$$\min_G \max_D V(D, G) = \mathbb{E}_{x \sim p_{data}}[\log D(x)] + \mathbb{E}_{z \sim p_z}[\log(1-D(G(z)))]$$

**CTGAN Modifications**:
- **Mode-specific normalization**: Handles continuous variables
- **Conditional generator**: $G(z, c)$ where $c$ is categorical condition
- **Gradient penalty**: For WGAN-GP training stability

**Generator Architecture**:
- Input: Latent vector $z \sim \mathcal{N}(0, I)$
- Residual blocks: $x_{l+1} = x_l + \text{ResBlock}(x_l)$
- Output: Continuous values + categorical probabilities

**Discriminator Architecture**:
- Input: Data sample $x$
- Multi-layer network with LeakyReLU activations
- Output: Probability $D(x) \in [0,1]$

**Training Process**:

1. **Discriminator Update**:
   $$\mathcal{L}_D = -\mathbb{E}_{x \sim p_{data}}[\log D(x)] - \mathbb{E}_{z \sim p_z}[\log(1-D(G(z)))] + \lambda_{GP} \cdot \text{GP}$$

   Where GP (Gradient Penalty) is:
   $$\text{GP} = \mathbb{E}_{\hat{x} \sim p_{\hat{x}}}[(\|\nabla_{\hat{x}} D(\hat{x})\|_2 - 1)^2]$$

   $\hat{x} = \alpha x + (1-\alpha)G(z)$ for $\alpha \sim \text{Uniform}(0,1)$

2. **Generator Update**:
   $$\mathcal{L}_G = -\mathbb{E}_{z \sim p_z}[\log D(G(z))] + \lambda_{div} \cdot \mathcal{L}_{diversity}$$

   Diversity loss prevents mode collapse:
   $$\mathcal{L}_{diversity} = -\min_{i \neq j} \|G(z_i) - G(z_j)\|_2$$

---

### `genuity.core_generator.ctgan.ctgan.utils.api.CTGANAPI`

**Class Overview**

High-level API for CTGAN synthetic tabular data generation.

---

### `CTGANAPI.__init__()`

**Function Signature**

```python
def __init__(self)
```

**Purpose**

Initializes CTGAN API instance.

**Returns**

Initialized `CTGANAPI` instance.

---

### `CTGANAPI.fit()`

**Function Signature**

```python
def fit(
    self,
    data: np.ndarray,
    continuous_cols: list,
    categorical_cols: list,
    epochs: int = 1000,
    **kwargs,
) -> dict
```

**Mathematical Foundation**

**Data Transformation**:
- Continuous columns: Kept as-is (assumed preprocessed)
- Categorical columns: Converted to one-hot encoding
  - For categorical column $j$ with $k$ classes:
    - Create $k$-dimensional one-hot vector
    - $v_i = 1$ if $x_j = i$, else $0$

**Training Process**:
1. Transform data: `[continuous, onehot_categorical]`
2. Initialize generator $G$ and discriminator $D$
3. For each epoch:
   - Sample batch from real data
   - Train discriminator: $\max_D V(D, G)$
   - Train generator: $\min_G V(D, G)$
   - Apply gradient penalty if enabled

**Technical Implementation**

1. **Compute Cardinalities**:
   ```python
   for col_idx in categorical_cols:
       unique_vals = np.unique(data[:, col_idx])
       cardinalities.append(len(unique_vals))
   ```

2. **One-Hot Encoding**:
   ```python
   for i, col_idx in enumerate(categorical_cols):
       col_data = data[:, col_idx].astype(int)
       n_classes = cardinalities[i]
       one_hot = np.zeros((len(data), n_classes))
       one_hot[np.arange(len(data)), col_data] = 1.0
   ```

3. **Model Creation**:
   ```python
   trainer = CTGANFactory.create_model(
       continuous_dims=list(range(len(continuous_cols))),
       categorical_dims=cardinalities,
       **kwargs
   )
   ```

4. **Training**:
   ```python
   losses = trainer.fit(transformed_data, epochs=epochs)
   ```

**Parameters**

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `data` | `np.ndarray` | Required | Input data (n_samples, n_features) |
| `continuous_cols` | `list` | Required | Column indices for continuous variables |
| `categorical_cols` | `list` | Required | Column indices for categorical variables |
| `epochs` | `int` | `1000` | Number of training epochs |
| `verbose` | `bool` | `True` | Print training progress |
| `learning_rate` | `float` | `2e-4` | Learning rate for optimizers |
| `batch_size` | `int` | `500` | Batch size for training |
| `latent_dim` | `int` | `128` | Latent space dimensionality |
| `hidden_dim` | `int` | `256` | Hidden layer dimensionality |
| `num_layers` | `int` | `3` | Number of residual blocks |
| `use_gradient_penalty` | `bool` | `True` | Enable gradient penalty |
| `gradient_penalty_weight` | `float` | `10.0` | Weight for gradient penalty |
| `diversity_loss_weight` | `float` | `0.1` | Weight for diversity loss |
| `use_spectral_norm` | `bool` | `True` | Use spectral normalization |

**Returns**

- **Type**: `dict`
- **Structure**: Training losses dictionary:
  ```python
  {
      "generator_loss": List[float],
      "discriminator_loss": List[float],
      "d_loss_real": List[float],
      "d_loss_fake": List[float],
      "gradient_penalty": List[float],
      "diversity_loss": List[float]
  }
  ```

**Examples**

```python
# Basic usage
from genuity.core_generator.ctgan.ctgan.utils.api import CTGANAPI

ctgan = CTGANAPI()
losses = ctgan.fit(
    data=preprocessed_data,
    continuous_cols=[0, 1, 2],
    categorical_cols=[3, 4],
    epochs=500
)

# Advanced configuration
losses = ctgan.fit(
    data=preprocessed_data,
    continuous_cols=[0, 1, 2],
    categorical_cols=[3, 4],
    epochs=1000,
    learning_rate=1e-4,
    batch_size=256,
    latent_dim=256,
    use_gradient_penalty=True
)
```

**Mathematical Example**

Given data:
```
age: [25, 30, 35]  (continuous)
income: [50000, 60000, 70000]  (continuous)
category: [0, 1, 0]  (categorical, 2 classes)
```

1. **One-Hot Encoding**:
   - `category`: [0, 1, 0] → [[1,0], [0,1], [1,0]]

2. **Transformed Data**:
   ```
   [25, 50000, 1, 0]
   [30, 60000, 0, 1]
   [35, 70000, 1, 0]
   ```

3. **Training**:
   - Generator learns: $G: \mathbb{R}^{128} \to \mathbb{R}^{2+2}$ (2 continuous + 2 categorical)
   - Discriminator learns: $D: \mathbb{R}^{4} \to [0,1]$

**Edge Cases & Warnings**

- **Small Datasets**: May require more epochs or smaller batch size
- **High Cardinality**: Categorical columns with many classes increase model complexity
- **Mode Collapse**: Monitor diversity loss; increase weight if needed
- **Training Instability**: Use gradient penalty and spectral normalization
- **Memory**: Large batch sizes may cause OOM errors

**Related Functions**

- `CTGANAPI.generate()`: Generate synthetic samples
- `CTGANAPI.save()`: Save trained model
- `CTGANAPI.load()`: Load saved model

---

### `CTGANAPI.generate()`

**Function Signature**

```python
def generate(self, n_samples: int) -> np.ndarray
```

**Mathematical Foundation**

**Generation Process**:

1. **Sample Latent Codes**:
   $$z \sim \mathcal{N}(0, I) \in \mathbb{R}^{d_{latent}}$$

2. **Generate via Generator**:
   $$\hat{x} = G(z)$$
   - Continuous part: Direct output
   - Categorical part: Softmax probabilities → argmax for hard assignment

3. **Reconstruct Original Format**:
   - Continuous: Keep as-is
   - Categorical: Convert one-hot back to label encoding

**Technical Implementation**

```python
# Step 1: Sample latent codes
z = sampler.sample(n_samples, device)

# Step 2: Generate with hard categorical
fake_data = generator(z, hard_categorical=True)
# Returns: [continuous_values, onehot_categorical]

# Step 3: Convert one-hot to labels
for cardinality in cardinalities:
    onehot_chunk = fake_data[:, start:start+cardinality]
    labels = np.argmax(onehot_chunk, axis=1)
    categorical_labels.append(labels)
```

**Parameters**

| Parameter | Type | Description |
|-----------|------|-------------|
| `n_samples` | `int` | Number of synthetic samples to generate |

**Returns**

- **Type**: `np.ndarray`
- **Shape**: `(n_samples, n_features)`
- **Format**: Same as input data (continuous + label-encoded categorical)

**Examples**

```python
# Generate synthetic data
synthetic = ctgan.generate(1000)
print(f"Generated {len(synthetic)} samples")
print(f"Shape: {synthetic.shape}")

# Use with postprocessor
synthetic_df = pd.DataFrame(synthetic, columns=feature_names)
original_space = postprocessor.inverse_transform_modified_data(synthetic_df)
```

**Mathematical Example**

1. Sample: $z = [0.5, -0.3, 1.2, ...] \in \mathbb{R}^{128}$
2. Generate: $G(z) = [28.5, 52000, 0.8, 0.2]$ (2 continuous + 2 categorical probs)
3. Hard categorical: argmax([0.8, 0.2]) = 0
4. Output: $[28.5, 52000, 0]$ (matches input format)

**Edge Cases & Warnings**

- **Model Not Fitted**: Raises `ValueError` if `fit()` not called
- **Inconsistent Output**: Ensure column order matches training data
- **Quality**: Generated samples may need filtering for outliers

---

### `CTGANAPI.save()` and `CTGANAPI.load()`

**Function Signatures**

```python
def save(self, filepath: str)
def load(self, filepath: str)
```

**Purpose**

Save/load trained CTGAN models.

**Examples**

```python
# Save model
ctgan.save("ctgan_model.pth")

# Load model
ctgan.load("ctgan_model.pth")
```

---

## TVAE

### Overview

**Tabular Variational Autoencoder (TVAE)** uses variational inference for tabular data generation. TVAE is more stable than GANs and provides a principled probabilistic framework.

**Mathematical Foundation**

**VAE Objective**:
$$\mathcal{L}(\theta, \phi) = \mathbb{E}_{q_\phi(z|x)}[\log p_\theta(x|z)] - \beta \cdot KL(q_\phi(z|x) \| p(z))$$

Where:
- $q_\phi(z|x)$: Encoder (approximate posterior) $q_\phi(z|x) = \mathcal{N}(z; \mu_\phi(x), \sigma_\phi^2(x))$
- $p_\theta(x|z)$: Decoder (generative model)
- $p(z) = \mathcal{N}(0, I)$: Prior (standard Gaussian)
- $\beta$: Weighting factor (β-VAE)

**Reparameterization Trick**:
$$z = \mu_\phi(x) + \sigma_\phi(x) \odot \epsilon, \quad \epsilon \sim \mathcal{N}(0, I)$$

**KL Divergence**:
$$KL(q_\phi(z|x) \| p(z)) = -\frac{1}{2}\sum_{i=1}^d [1 + \log\sigma_i^2 - \mu_i^2 - \sigma_i^2]$$

**Reconstruction Loss**:
- Continuous: MSE loss: $\mathcal{L}_{cont} = \|x_{cont} - \hat{x}_{cont}\|^2$
- Categorical: BCE loss: $\mathcal{L}_{cat} = -\sum_i [x_i \log \hat{x}_i + (1-x_i)\log(1-\hat{x}_i)]$

**KL Annealing**:
- Warmup strategy: $\beta_{epoch} = \min(1.0, \frac{epoch}{warmup\_epochs}) \cdot \beta_{max}$
- Prevents posterior collapse early in training

**TVAE Modifications**:
- Handles mixed data types (continuous + categorical)
- Multi-head decoder for different data types
- KL annealing for stable training

---

### `genuity.core_generator.tvae.tvae.utils.api.TVAEAPI`

**Class Overview**

High-level API for TVAE synthetic tabular data generation.

---

### `TVAEAPI.__init__()`

**Function Signature**

```python
def __init__(self, model_type: str = "basic")
```

**Parameters**

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `model_type` | `str` | `"basic"` | Model type (`"basic"` only in base package) |

**Returns**

Initialized `TVAEAPI` instance.

---

### `TVAEAPI.fit()`

**Function Signature**

```python
def fit(
    self,
    data: np.ndarray,
    continuous_cols: list,
    categorical_cols: list,
    epochs: int = 1000,
    **kwargs,
) -> dict
```

**Mathematical Foundation**

**Training Process**:

1. **Data Transformation**:
   - Continuous: Kept as-is
   - Categorical: One-hot encoded

2. **Forward Pass**:
   - Encode: $(\mu, \log\sigma^2) = \text{Encoder}(x)$
   - Sample: $z = \mu + \sigma \odot \epsilon$
   - Decode: $\hat{x} = \text{Decoder}(z)$

3. **Loss Computation**:
   $$\mathcal{L}_{total} = \mathcal{L}_{recon} + \beta_{epoch} \cdot \mathcal{L}_{KL}$$

4. **Backward Pass**:
   - Update encoder and decoder parameters via backpropagation

**Technical Implementation**

```python
# Forward pass
mu, logvar = encoder(data)
std = torch.exp(0.5 * logvar)
eps = torch.randn_like(std)
z = mu + eps * std  # Reparameterization trick

# Decode
recon = decoder(z)

# Loss computation
recon_loss = mse_loss(recon_cont, target_cont) + bce_loss(recon_cat, target_cat)
kl_loss = -0.5 * torch.sum(1 + logvar - mu.pow(2) - logvar.exp()) / batch_size
kl_weight = compute_kl_weight(epoch, total_epochs)
total_loss = recon_loss + kl_weight * kl_loss
```

**Parameters**

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `data` | `np.ndarray` | Required | Input data (n_samples, n_features) |
| `continuous_cols` | `list` | Required | Column indices for continuous variables |
| `categorical_cols` | `list` | Required | Column indices for categorical variables |
| `epochs` | `int` | `1000` | Number of training epochs |
| `verbose` | `bool` | `True` | Print training progress |
| `learning_rate` | `float` | `1e-3` | Learning rate |
| `latent_dim` | `int` | `128` | Latent space dimensionality |
| `hidden_dim` | `int` | `256` | Hidden layer dimensionality |
| `beta` | `float` | `1.0` | β-VAE weighting factor |
| `warmup_epochs` | `int` | `100` | KL annealing warmup epochs |
| `max_kl_weight` | `float` | `1.0` | Maximum KL weight |

**Returns**

- **Type**: `dict`
- **Structure**: Training losses:
  ```python
  {
      "recon": List[float],      # Reconstruction loss
      "kl": List[float],          # KL divergence loss
      "total": List[float],       # Total loss
      "kl_weight": List[float]    # KL weight per epoch
  }
  ```

**Examples**

```python
from genuity.core_generator.tvae.tvae.utils.api import TVAEAPI

tvae = TVAEAPI()
losses = tvae.fit(
    data=preprocessed_data,
    continuous_cols=[0, 1, 2],
    categorical_cols=[3, 4],
    epochs=500,
    beta=0.5,  # Lower beta = better reconstruction, less regularization
    latent_dim=64
)
```

**Mathematical Example**

Given data point $x = [25, 50000, 1, 0]$ (2 continuous + 2 categorical one-hot):

1. **Encode**: $(\mu, \log\sigma^2) = \text{Encoder}(x)$
   - $\mu = [0.5, -0.3, 1.2, ...]$
   - $\log\sigma^2 = [-1.0, 0.5, -0.8, ...]$

2. **Sample**: $z = \mu + \sigma \odot \epsilon$
   - $\epsilon \sim \mathcal{N}(0, I)$
   - $z = [0.52, -0.28, 1.18, ...]$

3. **Decode**: $\hat{x} = \text{Decoder}(z)$
   - $\hat{x}_{cont} = [24.8, 49500]$
   - $\hat{x}_{cat} = [0.85, 0.15]$ (probabilities)

4. **Loss**:
   - $\mathcal{L}_{recon} = (25-24.8)^2 + (50000-49500)^2 + \text{BCE}([1,0], [0.85, 0.15])$
   - $\mathcal{L}_{KL} = -\frac{1}{2}\sum[1 + \log\sigma^2 - \mu^2 - \sigma^2]$

**Edge Cases & Warnings**

- **Posterior Collapse**: Monitor KL loss; if too small (< 1e-4), increase β or warmup
- **Small Datasets**: May require more epochs or lower β
- **High Dimensionality**: Increase latent_dim for complex data
- **Training Stability**: Use KL annealing to prevent early collapse

---

### `TVAEAPI.generate()`

**Function Signature**

```python
def generate(self, n_samples: int) -> np.ndarray
```

**Mathematical Foundation**

**Generation Process**:

1. **Sample from Prior**:
   $$z \sim \mathcal{N}(0, I) \in \mathbb{R}^{d_{latent}}$$

2. **Decode**:
   $$\hat{x} = \text{Decoder}(z)$$

3. **Post-Process**:
   - Continuous: Keep as-is
   - Categorical: Convert probabilities to one-hot via argmax

**Technical Implementation**

```python
# Sample from prior
z = torch.randn(n_samples, latent_dim)

# Decode
samples = decoder(z)

# Convert categorical probabilities to one-hot
if n_cat > 0:
    cat_probs = samples[:, n_cont:]
    cat_onehot = (cat_probs == cat_probs.max(dim=1, keepdim=True)[0]).float()
    samples = torch.cat([samples[:, :n_cont], cat_onehot], dim=1)

# Convert one-hot back to labels
categorical_labels = []
for cardinality in cardinalities:
    onehot_chunk = samples[:, start:start+cardinality]
    labels = np.argmax(onehot_chunk, axis=1)
    categorical_labels.append(labels)
```

**Parameters**

| Parameter | Type | Description |
|-----------|------|-------------|
| `n_samples` | `int` | Number of synthetic samples to generate |

**Returns**

- **Type**: `np.ndarray`
- **Shape**: `(n_samples, n_features)`
- **Format**: Same as input (continuous + label-encoded categorical)

**Examples**

```python
# Generate synthetic data
synthetic = tvae.generate(1000)
print(f"Generated {len(synthetic)} samples")

# Get feature importance
importance = tvae.get_feature_importance()
```

**Mathematical Example**

1. Sample: $z \sim \mathcal{N}(0, I) = [0.3, -0.5, 1.1, ...]$
2. Decode: $\hat{x} = [28.2, 52000, 0.7, 0.3]$
3. Hard categorical: argmax([0.7, 0.3]) = 0
4. Output: $[28.2, 52000, 0]$

---

### `TVAEAPI.get_feature_importance()`

**Function Signature**

```python
def get_feature_importance(self) -> dict
```

**Purpose**

Analyzes feature importance using decoder weights or mutual information.

**Returns**

- **Type**: `dict`
- Feature importance scores (implementation-dependent)

---

### `TVAEAPI.save()` and `TVAEAPI.load()`

**Function Signatures**

```python
def save(self, filepath: str)
def load(self, filepath: str)
```

**Purpose**

Save/load trained TVAE models.

---

## TabuDiff

### Overview

**Tabular Diffusion Model (TabuDiff)** uses diffusion processes for synthetic data generation. Diffusion models have shown state-of-the-art results in image generation and are adapted here for tabular data.

**Mathematical Foundation**

**Diffusion Process**:

**Forward Process (Adding Noise)**:
$$q(x_t | x_{t-1}) = \mathcal{N}(x_t; \sqrt{1-\beta_t}x_{t-1}, \beta_t I)$$

Where $\beta_t$ is the noise schedule (variance schedule).

**Closed-Form Forward Process**:
$$q(x_t | x_0) = \mathcal{N}(x_t; \sqrt{\bar{\alpha}_t}x_0, (1-\bar{\alpha}_t)I)$$

Where:
- $\alpha_t = 1 - \beta_t$
- $\bar{\alpha}_t = \prod_{s=1}^t \alpha_s$

**Reverse Process (Denoising)**:
$$p_\theta(x_{t-1} | x_t) = \mathcal{N}(x_{t-1}; \mu_\theta(x_t, t), \Sigma_\theta(x_t, t))$$

**Training Objective (Denoising Score Matching)**:
$$\mathcal{L} = \mathbb{E}_{t, x_0, \epsilon}[\|\epsilon - \epsilon_\theta(x_t, t)\|^2]$$

Where:
- $t \sim \text{Uniform}(1, T)$
- $\epsilon \sim \mathcal{N}(0, I)$
- $x_t = \sqrt{\bar{\alpha}_t}x_0 + \sqrt{1-\bar{\alpha}_t}\epsilon$

**Sampling (Reverse Process)**:
$$x_{t-1} = \frac{1}{\sqrt{\alpha_t}}\left(x_t - \frac{\beta_t}{\sqrt{1-\bar{\alpha}_t}}\epsilon_\theta(x_t, t)\right) + \sigma_t z$$

Where $z \sim \mathcal{N}(0, I)$ and $\sigma_t$ is the sampling variance.

**Noise Schedule**:
- Linear: $\beta_t = \frac{t}{T} \cdot (\beta_{max} - \beta_{min}) + \beta_{min}$
- Cosine: $\bar{\alpha}_t = \frac{\cos(\pi t / 2T + s)}{\cos(s)}$ where $s$ is offset

---

### `genuity.core_generator.tabudiff.basic.utils.api.TabuDiffAPI`

**Class Overview**

High-level API for TabuDiff synthetic tabular data generation.

---

### `TabuDiffAPI.__init__()`

**Function Signature**

```python
def __init__(self, config: TabuDiffConfig | None = None)
```

**Parameters**

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `config` | `TabuDiffConfig` | `None` | Configuration object (creates default if None) |

**Default Configuration**:
- `num_steps`: 1000 (diffusion steps)
- `beta_min`: 0.0001
- `beta_max`: 0.02
- `learning_rate`: 1e-4
- `batch_size`: 128
- `num_epochs`: 1000
- `hidden_dim`: 256
- `num_layers`: 4
- `normalize_data`: True

**Returns**

Initialized `TabuDiffAPI` instance.

---

### `TabuDiffAPI.fit_dataframe()`

**Function Signature**

```python
def fit_dataframe(self, df: pd.DataFrame) -> nn.Module
```

**Mathematical Foundation**

**Training Process**:

1. **Data Normalization**:
   $$x_{norm} = \frac{x - \mu}{\sigma + \epsilon}$$

2. **Forward Diffusion**:
   - Sample $t \sim \text{Uniform}(1, T)$
   - Sample $\epsilon \sim \mathcal{N}(0, I)$
   - Compute: $x_t = \sqrt{\bar{\alpha}_t}x_0 + \sqrt{1-\bar{\alpha}_t}\epsilon$

3. **Score Network Prediction**:
   $$\hat{\epsilon} = \epsilon_\theta(x_t, t)$$

4. **Loss Computation**:
   $$\mathcal{L} = \|\epsilon - \hat{\epsilon}\|^2$$

5. **Backward Pass**:
   - Update score network parameters

**Technical Implementation**

```python
# Normalize data
data_mean = data.mean(dim=0)
data_std = data.std(dim=0) + 1e-8
data = (data - data_mean) / data_std

# Training loop
for epoch in range(num_epochs):
    for batch in batches:
        x0 = batch

        # Sample timestep
        t = torch.randint(0, num_steps, (batch_size,))

        # Sample noise
        eps = torch.randn_like(x0)

        # Forward diffusion
        alpha_bar = scheduler.alphas_cumprod[t]
        xt = torch.sqrt(alpha_bar).unsqueeze(1) * x0 + \
             torch.sqrt(1 - alpha_bar).unsqueeze(1) * eps

        # Predict noise
        t_cont = t.float() / (num_steps - 1)
        eps_pred = score_network(xt, t_cont.unsqueeze(1))

        # Loss
        loss = torch.mean((eps_pred - eps) ** 2)

        # Backward pass
        loss.backward()
        optimizer.step()
```

**Parameters**

| Parameter | Type | Description |
|-----------|------|-------------|
| `df` | `pd.DataFrame` | Input DataFrame to train on |

**Returns**

- **Type**: `nn.Module`
- Trained score network model

**Examples**

```python
from genuity.core_generator.tabudiff.basic.utils.api import TabuDiffAPI

tabudiff = TabuDiffAPI()
model = tabudiff.fit_dataframe(df)

# Or train from CSV
model = tabudiff.fit_csv("data.csv")
```

**Mathematical Example**

Given data point $x_0 = [25, 50000]$:

1. **Normalize**: $x_0 = \frac{[25, 50000] - [30, 55000]}{[5, 5000]} = [-1, -1]$

2. **Forward Diffusion** (t=500):
   - $\bar{\alpha}_{500} = 0.5$
   - $\epsilon = [0.3, -0.2]$
   - $x_{500} = \sqrt{0.5} \cdot [-1, -1] + \sqrt{0.5} \cdot [0.3, -0.2] = [-0.35, -0.85]$

3. **Score Network**: $\hat{\epsilon} = \epsilon_\theta(x_{500}, 500/1000) = [0.28, -0.22]$

4. **Loss**: $\mathcal{L} = \|[0.3, -0.2] - [0.28, -0.22]\|^2 = 0.0008$

**Edge Cases & Warnings**

- **Memory**: Large datasets may require smaller batch sizes
- **Training Time**: Diffusion models require more epochs than GANs/VAEs
- **Normalization**: Data is normalized internally; denormalize after generation
- **Convergence**: Monitor loss; should decrease steadily

---

### `TabuDiffAPI.generate_dataframe()`

**Function Signature**

```python
def generate_dataframe(self, num_samples: int | None = None) -> pd.DataFrame
```

**Mathematical Foundation**

**Sampling Process**:

1. **Initialize**: $x_T \sim \mathcal{N}(0, I)$

2. **Reverse Diffusion** (for $t = T, T-1, ..., 1$):
   $$x_{t-1} = \frac{1}{\sqrt{\alpha_t}}\left(x_t - \frac{\beta_t}{\sqrt{1-\bar{\alpha}_t}}\epsilon_\theta(x_t, t)\right) + \sigma_t z$$

   Where:
   - $\sigma_t = \beta_t$ (DDPM) or $\sigma_t = \sqrt{\beta_t(1-\bar{\alpha}_{t-1})/(1-\bar{\alpha}_t)}$ (DDIM)
   - $z \sim \mathcal{N}(0, I)$

3. **Denormalize**:
   $$x_{final} = x_0 \cdot \sigma + \mu$$

**Technical Implementation**

```python
# Initialize
x = torch.randn(num_samples, feature_dim, device=device)

# Reverse diffusion
for t in reversed(range(num_steps)):
    t_tensor = torch.full((num_samples,), t, device=device)
    t_cont = t_tensor.float() / (num_steps - 1)

    # Predict noise
    eps_pred = score_network(x, t_cont.unsqueeze(1))

    # Compute coefficients
    alpha_t = scheduler.alphas[t]
    alpha_bar_t = scheduler.alphas_cumprod[t]
    alpha_bar_t_prev = scheduler.alphas_cumprod[t-1] if t > 0 else 1.0

    # Denoise step
    pred_x0 = (x - torch.sqrt(1 - alpha_bar_t) * eps_pred) / torch.sqrt(alpha_bar_t)
    x = torch.sqrt(alpha_bar_t_prev) * pred_x0 + \
        torch.sqrt(1 - alpha_bar_t_prev) * eps_pred

    # Add noise (except last step)
    if t > 0:
        noise = torch.randn_like(x)
        x = x + scheduler.betas[t] * noise

# Denormalize
x = x * data_std + data_mean
```

**Parameters**

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `num_samples` | `int` | `None` | Number of samples (uses config default if None) |

**Returns**

- **Type**: `pd.DataFrame`
- Generated synthetic DataFrame

**Examples**

```python
# Generate synthetic data
synthetic_df = tabudiff.generate_dataframe(1000)
print(f"Generated {len(synthetic_df)} samples")
print(synthetic_df.head())
```

**Mathematical Example**

**Sampling** (T=1000, t=500):

1. **Current State**: $x_{500} = [0.5, -0.3]$

2. **Predict Noise**: $\hat{\epsilon} = \epsilon_\theta(x_{500}, 0.5) = [0.2, -0.1]$

3. **Predict $x_0$**:
   $$\hat{x}_0 = \frac{x_{500} - \sqrt{1-\bar{\alpha}_{500}}\hat{\epsilon}}{\sqrt{\bar{\alpha}_{500}}} = \frac{[0.5, -0.3] - \sqrt{0.5}[0.2, -0.1]}{\sqrt{0.5}} = [0.3, -0.4]$$

4. **Sample $x_{499}$**:
   $$x_{499} = \sqrt{\bar{\alpha}_{499}}\hat{x}_0 + \sqrt{1-\bar{\alpha}_{499}}\hat{\epsilon} + \sigma_{500}z$$

5. **Repeat** until $t=0$

**Edge Cases & Warnings**

- **Model Not Trained**: Raises `RuntimeError` if `fit_dataframe()` not called
- **Sampling Time**: Reverse diffusion is slower than GAN/VAE generation
- **Quality**: Higher `num_steps` improves quality but increases generation time

---

### `TabuDiffAPI.fit_csv()` and `TabuDiffAPI.save()` / `TabuDiffAPI.load()`

**Function Signatures**

```python
def fit_csv(self, csv_path: str) -> nn.Module
def save(self, path: str | None = None) -> str
def load(self, feature_dim: int, path: str | None = None) -> nn.Module
```

**Purpose**

- `fit_csv()`: Train from CSV file
- `save()`: Save trained model
- `load()`: Load saved model (requires `feature_dim`)

**Examples**

```python
# Train from CSV
tabudiff.fit_csv("data.csv")

# Save model
tabudiff.save("tabudiff_model.pt")

# Load model
tabudiff.load(feature_dim=10, path="tabudiff_model.pt")
```

---

## Masked Predictor

### Overview

**Masked Predictor** is a synthetic data generation method that trains predictive models on masked data and uses them to generate new samples. This approach is particularly effective for datasets with strong feature dependencies.

**Mathematical Foundation**

**Core Idea**:
- Train a predictor $f_\theta$ to predict one feature given others
- Use the predictor to generate new samples iteratively

**Training Process**:
1. For each feature $j$:
   - Mask feature $j$: $X_{-j}$ (all features except $j$)
   - Train predictor: $f_j: X_{-j} \to X_j$
   - Learn: $f_j = \arg\min_f \mathbb{E}[\mathcal{L}(f(X_{-j}), X_j)]$

2. **Generation Process**:
   - Initialize: $x^{(0)} \sim p_{init}$
   - For iteration $i = 1, ..., I$:
     - For each feature $j$:
       - Predict: $\hat{x}_j = f_j(x^{(i-1)}_{-j})$
       - Update: $x^{(i)}_j = \hat{x}_j$ (or sample from $p(\hat{x}_j)$)

**Loss Functions**:
- Continuous: MSE: $\mathcal{L} = \|x_j - \hat{x}_j\|^2$
- Categorical: Cross-entropy: $\mathcal{L} = -\sum_k x_{j,k} \log \hat{x}_{j,k}$

---

### `genuity.core_generator.masked_predictor.utils.api.MaskedPredictorAPI`

**Class Overview**

High-level API for Masked Predictor synthetic data generation.

---

### `MaskedPredictorAPI.__init__()`

**Function Signature**

```python
def __init__(self, **config_kwargs)
```

**Parameters**

| Parameter | Type | Description |
|-----------|------|-------------|
| `**config_kwargs` | `dict` | Configuration parameters (model type, etc.) |

**Returns**

Initialized `MaskedPredictorAPI` instance.

---

### `MaskedPredictorAPI.fit()`

**Function Signature**

```python
def fit(self, df: pd.DataFrame)
```

**Purpose**

Trains predictive models for each feature.

**Parameters**

| Parameter | Type | Description |
|-----------|------|-------------|
| `df` | `pd.DataFrame` | Input DataFrame to train on |

**Examples**

```python
from genuity.core_generator.masked_predictor.utils.api import MaskedPredictorAPI

predictor = MaskedPredictorAPI()
predictor.fit(df)
```

---

### `MaskedPredictorAPI.generate()`

**Function Signature**

```python
def generate(self) -> pd.DataFrame
```

**Purpose**

Generates synthetic data using trained predictors.

**Returns**

- **Type**: `pd.DataFrame`
- Generated synthetic DataFrame

**Examples**

```python
synthetic_df = predictor.generate()
print(f"Generated {len(synthetic_df)} samples")
```

---

### `MaskedPredictorAPI.fit_generate()`

**Function Signature**

```python
def fit_generate(self, df: pd.DataFrame) -> pd.DataFrame
```

**Purpose**

Fits the model and generates synthetic data in one step.

**Parameters**

| Parameter | Type | Description |
|-----------|------|-------------|
| `df` | `pd.DataFrame` | Input DataFrame |

**Returns**

- **Type**: `pd.DataFrame`
- Generated synthetic DataFrame

**Examples**

```python
synthetic_df = predictor.fit_generate(df)
```

---

## Differential Privacy

### `genuity.DifferentialPrivacyProcessor`

**Class Overview**

Applies differential privacy to preprocessed DataFrames.

**Mathematical Foundation**

**Differential Privacy Definition**:
A mechanism $M$ is $(\epsilon, \delta)$-differentially private if:
$$P(M(D) \in S) \leq e^\epsilon P(M(D') \in S) + \delta$$

For all datasets $D, D'$ differing in one record.

**Laplace Mechanism**:
For query $f$ with sensitivity $\Delta f$:
$$M(x) = f(x) + \text{Laplace}(0, \Delta f / \epsilon)$$

**Gaussian Mechanism**:
$$M(x) = f(x) + \mathcal{N}(0, \sigma^2)$$
Where $\sigma = \frac{\sqrt{2\ln(1.25/\delta)}\Delta f}{\epsilon}$

---

### `DifferentialPrivacyProcessor.__init__()`

**Function Signature**

```python
def __init__(
    self,
    epsilon: float = 1.0,
    delta: float = 1e-5,
    noise_scale: float = 0.1,
    categorical_noise_prob: float = 0.05,
    numerical_noise_std: float = 0.01,
    random_state: Optional[int] = None,
)
```

**Parameters**

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `epsilon` | `float` | `1.0` | Privacy budget (lower = more private) |
| `delta` | `float` | `1e-5` | Privacy parameter |
| `noise_scale` | `float` | `0.1` | Scale factor for noise |
| `categorical_noise_prob` | `float` | `0.05` | Probability of flipping categorical values |
| `numerical_noise_std` | `float` | `0.01` | Standard deviation for numerical noise |
| `random_state` | `int` | `None` | Random seed |

---

### `DifferentialPrivacyProcessor.apply_dp()`

**Function Signature**

```python
def apply_dp(
    self,
    df: pd.DataFrame,
    method: str = "minimal",
    preserve_columns: Optional[List[str]] = None,
) -> pd.DataFrame
```

**Methods**:

1. **`"minimal"`**: Adds minimal Gaussian noise
2. **`"laplace"`**: Uses Laplace mechanism
3. **`"gaussian"`**: Uses Gaussian mechanism

**Examples**

```python
processor = genuity.DifferentialPrivacyProcessor(epsilon=1.0)
dp_df = processor.apply_dp(df, method="laplace")
```

---

## Evaluation Framework

### `genuity.evaluate_synthetic_data_comprehensive()`

**Function Signature**

```python
def evaluate_synthetic_data_comprehensive(
    real_data: pd.DataFrame,
    synthetic_data: pd.DataFrame,
    target_column: Optional[str] = None,
    categorical_columns: Optional[List[str]] = None,
    generate_plots: bool = True,
    save_plots_path: str = "evaluation_plots.png",
) -> Dict
```

**Purpose**

Comprehensive evaluation across 5 dimensions:
1. **Similarity**: Statistical similarity metrics
2. **Utility**: Downstream task performance
3. **Privacy**: Privacy preservation metrics
4. **Detectability**: How detectable is synthetic data
5. **Missingness**: Missing value pattern preservation

**Metrics Included**:

- **Similarity**: KS test, Wasserstein distance, correlation similarity
- **Utility**: TSTR, TRTS, prediction agreement
- **Privacy**: Membership inference, attribute inference
- **Detectability**: Classifier AUC
- **Missingness**: Pattern similarity

**Returns**

- **Type**: `dict`
- Comprehensive results dictionary

**Examples**

```python
results = genuity.evaluate_synthetic_data_comprehensive(
    real_data=original_df,
    synthetic_data=synthetic_df,
    target_column="target"
)

print(f"Overall score: {results['overall_scores']['overall']}")
```

---

## Utilities

### `genuity.print_genuity_banner()`

Prints the Genuity library banner on import.

---

## Conclusion

This comprehensive technical documentation covers all core functionality of the Genuity library. Each module is documented with:

- **Mathematical foundations**: Theoretical background and formulas
- **Technical implementation**: Step-by-step algorithms
- **Parameter descriptions**: Complete parameter tables with defaults
- **Examples**: Basic, advanced, and real-world usage
- **Edge cases**: Common pitfalls and warnings
- **Related functions**: Cross-references to related methods

### Complete Workflow Example

```python
import genuity
import pandas as pd
import numpy as np

# 1. Activate license
genuity.activate_license("YOUR_LICENSE_KEY")

# 2. Load data
df = pd.read_csv("data.csv")

# 3. Preprocess
preprocessor = genuity.TabularPreprocessor(
    scaler_type="standard",
    encoding_strategy="onehot",
    imputation_strategy="ml"
)
preprocessed = preprocessor.fit_transform(df)

# 4. Prepare for model
data = preprocessed["preprocessed"].values
continuous_cols = list(range(len(preprocessor.continuous_cols_)))
categorical_cols = list(range(len(continuous_cols),
                              len(continuous_cols) + len(preprocessor.categorical_cols_)))

# 5. Train generative model (e.g., CTGAN)
from genuity.core_generator.ctgan.ctgan.utils.api import CTGANAPI

ctgan = CTGANAPI()
losses = ctgan.fit(
    data=data,
    continuous_cols=continuous_cols,
    categorical_cols=categorical_cols,
    epochs=500
)

# 6. Generate synthetic data
synthetic_raw = ctgan.generate(1000)

# 7. Postprocess
postprocessor = genuity.TabularPostprocessor(preprocessor_object=preprocessor)
synthetic_df = pd.DataFrame(synthetic_raw, columns=preprocessed["preprocessed"].columns)
original_space_df = postprocessor.inverse_transform_modified_data(synthetic_df)

# 8. Evaluate
results = genuity.evaluate_synthetic_data_comprehensive(
    real_data=df,
    synthetic_data=original_space_df,
    target_column="target"
)

print(f"Overall quality score: {results['overall_scores']['overall']:.4f}")
```

### Model Selection Guide

| Model | Best For | Training Time | Quality | Stability |
|-------|----------|---------------|---------|-----------|
| **Copula** | Fast prototyping, interpretable | Fast | Good | Very Stable |
| **CTGAN** | Complex distributions, high quality | Medium | Excellent | Moderate |
| **TVAE** | Stable training, probabilistic | Medium | Good | Very Stable |
| **TabuDiff** | Highest quality, complex data | Slow | Excellent | Stable |
| **Masked Predictor** | Strong feature dependencies | Fast | Good | Stable |

### Performance Considerations

- **Memory**: Large datasets may require chunking or smaller batch sizes
- **Training Time**: CTGAN/Tabudiff require more epochs than Copula
- **GPU**: CTGAN, TVAE, TabuDiff benefit significantly from GPU acceleration
- **Data Size**: Minimum 100-1000 samples recommended for stable training

### Best Practices

1. **Always preprocess**: Use `TabularPreprocessor` before training
2. **Validate activation**: Check `genuity.check_activation()` before use
3. **Save models**: Use `save()` methods to persist trained models
4. **Evaluate quality**: Always run evaluation metrics on synthetic data
5. **Handle edge cases**: Check for NaN, infinite values before preprocessing
6. **Monitor training**: Watch loss curves for convergence issues
7. **Hyperparameter tuning**: Adjust learning rates, batch sizes based on data

### Troubleshooting

**Common Issues**:

1. **License Activation Fails**:
   - Check license format (should be base64-encoded string)
   - Verify expiration date
   - Ensure `cryptography` package installed

2. **Training Diverges**:
   - Reduce learning rate
   - Increase batch size
   - Use gradient clipping
   - Check data preprocessing

3. **Poor Quality Synthetic Data**:
   - Increase training epochs
   - Adjust model architecture (hidden_dim, num_layers)
   - Check data preprocessing quality
   - Try different models

4. **Memory Errors**:
   - Reduce batch size
   - Use data chunking
   - Reduce model size (hidden_dim, latent_dim)

5. **Postprocessing Fails**:
   - Ensure preprocessor and postprocessor match
   - Check column order consistency
   - Verify encoding strategy compatibility

---

## References

### Academic Papers

1. **Copulas**:
   - Sklar, A. (1959). "Fonctions de répartition à n dimensions et leurs marges"
   - Nelsen, R. B. (2006). "An Introduction to Copulas"

2. **CTGAN**:
   - Xu, L., et al. (2019). "Modeling Tabular data using Conditional GAN"
   - NeurIPS 2019

3. **TVAE**:
   - Kingma, D. P., & Welling, M. (2013). "Auto-Encoding Variational Bayes"
   - ICLR 2014

4. **Diffusion Models**:
   - Ho, J., et al. (2020). "Denoising Diffusion Probabilistic Models"
   - NeurIPS 2020
   - Song, J., et al. (2020). "Score-Based Generative Modeling through Stochastic Differential Equations"
   - NeurIPS 2020

5. **Differential Privacy**:
   - Dwork, C., & Roth, A. (2014). "The Algorithmic Foundations of Differential Privacy"
   - Foundations and Trends in Theoretical Computer Science

### Software Libraries

- **PyTorch**: Deep learning framework
- **NumPy**: Numerical computing
- **Pandas**: Data manipulation
- **Scikit-learn**: Machine learning utilities
- **SDMetrics**: Synthetic data evaluation metrics

---

## Appendix

### Mathematical Notation

- $x$: Data sample
- $X$: Data matrix
- $z$: Latent variable
- $\theta$: Model parameters
- $\phi$: Encoder parameters (VAE)
- $\epsilon$: Noise/error term
- $\mathcal{N}(\mu, \sigma^2)$: Normal distribution
- $\mathbb{E}[\cdot]$: Expectation
- $\mathcal{L}$: Loss function
- $KL(\cdot \| \cdot)$: Kullback-Leibler divergence
- $\nabla$: Gradient operator

### Glossary

- **Copula**: Function that links marginal distributions to form joint distribution
- **GAN**: Generative Adversarial Network
- **VAE**: Variational Autoencoder
- **Diffusion Model**: Generative model based on iterative denoising
- **Differential Privacy**: Privacy-preserving mechanism
- **TSTR**: Train on Synthetic, Test on Real
- **TRTS**: Train on Real, Test on Synthetic
- **PII**: Personally Identifiable Information
- **IQR**: Interquartile Range
- **PCA**: Principal Component Analysis

---

*Documentation Version: 1.0.0*
*Last Updated: 2024*
*Library Version: 1.0.0*

