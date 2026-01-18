import sys
import pandas as pd
import numpy as np
import logging
import time
from sklearn.model_selection import train_test_split
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score, f1_score
from sklearn.preprocessing import LabelEncoder

# Add service to path
sys.path.insert(0, r'd:\vulpix\services\balancing\src')
from app.core.service import BalancingService

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# Reduce noise
logging.getLogger("app.core.service").setLevel(logging.WARNING)

LOG_FILE = r'd:\vulpix\services\balancing\benchmark_results.log'

def log(msg):
    print(msg)
    with open(LOG_FILE, 'a', encoding='utf-8') as f:
        f.write(msg + '\n')

def get_encoders(df, target_col):
    encoders = {}
    for col in df.columns:
        if col == target_col:
            continue
        if df[col].dtype == 'object':
            le = LabelEncoder()
            le.fit(df[col].astype(str))
            encoders[col] = le
    return encoders

def encode_df(df, encoders):
    df_encoded = df.copy()
    for col, le in encoders.items():
        if col in df_encoded.columns:
            known_classes = set(le.classes_)
            df_encoded[col] = df_encoded[col].astype(str).apply(lambda x: x if x in known_classes else list(known_classes)[0])
            df_encoded[col] = le.transform(df_encoded[col])
    return df_encoded

def evaluate_strategy(name, strategy_func, df_train_raw, df_test_enc, y_test, encoders, target_col, max_count=None):
    start_time = time.time()
    try:
        if name == "Baseline":
            df_balanced = df_train_raw.copy()
        elif name == "Simple Undersample" or name == "Hybrid Balance":
             df_balanced = strategy_func(df_train_raw, target_col)
        else:
             df_balanced = strategy_func(df_train_raw, target_col, max_count)
        
        # Prepare for ML
        X_res = df_balanced.drop(columns=[target_col])
        y_res = df_balanced[target_col]
        X_res_enc = encode_df(X_res, encoders)
        
        # Train
        clf = RandomForestClassifier(n_estimators=100, max_depth=None, random_state=42, n_jobs=-1)
        clf.fit(X_res_enc, y_res)
        
        # Test
        y_pred = clf.predict(df_test_enc)
        
        acc = accuracy_score(y_test, y_pred)
        f1 = f1_score(y_test, y_pred, average='macro')
        
        duration = time.time() - start_time
        log(f"  | {name:<20} | {acc:.2%}   | {f1:.4f}   | {duration:.1f}s |")
        return acc, f1
        
    except Exception as e:
        log(f"  | {name:<20} | FAILED     | N/A      | {time.time() - start_time:.1f}s | err: {str(e)[:20]}")
        return 0, 0

def run_benchmark(file_path, target_col, dataset_name, limit_rows=1000):
    log(f"\n{'='*80}")
    log(f" BENCHMARKING: {dataset_name}")
    log(f"{'='*80}")
    
    try:
        df = pd.read_csv(file_path)
        # Drop columns that are completely empty first (e.g. Unnamed: 32 in breast cancer)
        df = df.dropna(axis=1, how='all')
        # Then drop rows with missing values
        df = df.dropna()
        
        # Subsample for speed/feasibility if needed
        # Crucial: Subsample BEFORE split to ensure consistent distribution
        if len(df) > limit_rows:
            log(f"Subsampling from {len(df)} to {limit_rows} rows for high-speed benchmark...")
            df = df.sample(limit_rows, random_state=42)
            
        # Encode Target
        le_target = LabelEncoder()
        if df[target_col].dtype == 'object':
            df[target_col] = le_target.fit_transform(df[target_col])
            
        # Feature Encoders
        encoders = get_encoders(df.drop(columns=[target_col]), target_col)
        
        # Split
        X = df.drop(columns=[target_col])
        y = df[target_col]
        
        # Check class distribution before split
        min_class_samples = y.value_counts().min()
        stratify_param = y if min_class_samples >= 2 else None
        
        if stratify_param is None:
             log(f"WARNING: Tiny classes detected (min {min_class_samples}), disabling stratification.")
        
        X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.25, stratify=stratify_param, random_state=42)
        
        # Prepare DataFrames
        df_train_raw = X_train.copy()
        df_train_raw[target_col] = y_train
        
        df_test_enc = encode_df(X_test, encoders)
        
        service = BalancingService()
        max_count = df_train_raw[target_col].value_counts().max()
        
        log(f"Train Size: {len(X_train)} | Test Size: {len(X_test)}")
        log("Results Table (Machine Learning Efficacy):")
        log(f"  | {'Strategy':<20} | Accuracy | F1 Macro | Time |")
        log(f"  | {'-'*20} | {'-'*8} | {'-'*8} | {'-'*4} |")
        
        # 1. Baseline
        evaluate_strategy("Baseline", None, df_train_raw, df_test_enc, y_test, encoders, target_col)
        
        # 2. Strategies
        evaluate_strategy("Simple Oversample", service._simple_oversample, df_train_raw, df_test_enc, y_test, encoders, target_col, max_count)
        evaluate_strategy("Simple Undersample", service._simple_undersample, df_train_raw, df_test_enc, y_test, encoders, target_col)
        evaluate_strategy("Hybrid Balance", service._hybrid_balance, df_train_raw, df_test_enc, y_test, encoders, target_col)
        evaluate_strategy("SMOTE", service._smote_balance, df_train_raw, df_test_enc, y_test, encoders, target_col, max_count)
        evaluate_strategy("TabuDiff", service._tabudiff_balance, df_train_raw, df_test_enc, y_test, encoders, target_col, max_count)
        
    except Exception as e:
        log(f"CRITICAL ERROR: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    with open(LOG_FILE, 'w', encoding='utf-8') as f:
        f.write("High Accuracy Benchmark Run\n")
        
    run_benchmark(r'd:\vulpix\data.csv', 'diagnosis', 'Breast Cancer (Binary)')
    run_benchmark(r'd:\vulpix\dataset_diperbaiki.csv', 'Outcome', 'Diabetes (Binary)', limit_rows=2000)
    run_benchmark(r'd:\vulpix\wine_quality_merged.csv', 'quality', 'Wine Quality (Multiclass)', limit_rows=2000) 
    # Wine Quality limited to 500 to allow TabuDiff to finish reasonably fast for "demo" numbers
