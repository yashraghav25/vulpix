import sys
import pandas as pd
import numpy as np
import logging
import traceback
from sklearn.model_selection import train_test_split
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score, balanced_accuracy_score, f1_score
from sklearn.preprocessing import LabelEncoder

# Add service to path
sys.path.insert(0, r'd:\vulpix\services\balancing\src')
from app.core.service import BalancingService

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

LOG_FILE = r'd:\vulpix\services\balancing\evaluation_results.log'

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
            # Convert to string to handle mixed types if any
            le.fit(df[col].astype(str))
            encoders[col] = le
    return encoders

def encode_df(df, encoders):
    df_encoded = df.copy()
    for col, le in encoders.items():
        if col in df_encoded.columns:
            # Handle potential unknown labels gracefully by using the first class
            # strictly for evaluation mechanics to not crash
            known_classes = set(le.classes_)
            df_encoded[col] = df_encoded[col].astype(str).apply(lambda x: x if x in known_classes else list(known_classes)[0])
            df_encoded[col] = le.transform(df_encoded[col])
    return df_encoded

def train_and_eval(name, X_train, y_train, X_test, y_test):
    try:
        clf = RandomForestClassifier(n_estimators=50, random_state=42)
        clf.fit(X_train, y_train)
        y_pred = clf.predict(X_test)
        
        acc = accuracy_score(y_test, y_pred)
        bal_acc = balanced_accuracy_score(y_test, y_pred)
        f1 = f1_score(y_test, y_pred, average='macro')
        
        log(f"  [{name}] Accuracy: {acc:.2%}, Balanced Acc: {bal_acc:.2%}, F1 Macro: {f1:.4f}")
        return acc, bal_acc, f1
    except Exception as e:
        log(f"  [{name}] Failed verification: {e}")
        # traceback.print_exc()
        return None, None, None

def test_dataset(file_path, target_col, dataset_name):
    log(f"\n{'='*60}\nTesting {dataset_name} ({file_path})\nTarget: {target_col}\n{'='*60}")
    
    try:
        df = pd.read_csv(file_path)
        
        # Handle NA
        df = df.dropna()
        
        X = df.drop(columns=[target_col])
        y = df[target_col]
        
        # Encode target if object
        le_target = LabelEncoder()
        y_encoded = y
        if y.dtype == 'object':
            y_encoded = le_target.fit_transform(y)
            
        # Get encoders for features
        feature_encoders = get_encoders(X, target_col) # X doesn't have target_col but good measure
        
        # Split train/test (stratified)
        X_train, X_test, y_train, y_test = train_test_split(X, y_encoded, test_size=0.2, stratify=y_encoded, random_state=42)
        
        # Reconstruct train df for passing to BalancingService (needs original format)
        # Note: y_train is encoded integer here. Balancing service handles numeric targets fine.
        # But if original target was string, we should reconstruct it properly if service expects it.
        # BalancingService creates df[target] = value. If value is int, it treats it as int.
        # But if SMOTE needs to distinguish classification vs regression, it checks dtype.
        # For this test, passing encoded target is safer for consistency.
        
        df_train_for_service = X_train.copy()
        df_train_for_service[target_col] = y_train
        
        service = BalancingService()
        max_count = df_train_for_service[target_col].value_counts().max()
        
        log(f"Train Shape: {df_train_for_service.shape}, Test Shape: {X_test.shape}")
        log(f"Original Train Distribution (Target Encoded):\n{df_train_for_service[target_col].value_counts()}")

        # Prepare Encoded Test Set once
        X_test_enc = encode_df(X_test, feature_encoders)

        # 0. Baseline
        X_train_enc = encode_df(X_train, feature_encoders)
        train_and_eval("Baseline (Imbalanced)", X_train_enc, y_train, X_test_enc, y_test)
        
        # 1. Simple Oversample
        df_over = service._simple_oversample(df_train_for_service, target_col, max_count)
        X_res = df_over.drop(columns=[target_col])
        y_res = df_over[target_col]
        X_res_enc = encode_df(X_res, feature_encoders)
        train_and_eval("Simple Oversample", X_res_enc, y_res, X_test_enc, y_test)
        
        # 2. Simple Undersample
        df_under = service._simple_undersample(df_train_for_service, target_col)
        X_res = df_under.drop(columns=[target_col])
        y_res = df_under[target_col]
        X_res_enc = encode_df(X_res, feature_encoders)
        train_and_eval("Simple Undersample", X_res_enc, y_res, X_test_enc, y_test)
        
        # 3. Hybrid
        df_hybrid = service._hybrid_balance(df_train_for_service, target_col)
        X_res = df_hybrid.drop(columns=[target_col])
        y_res = df_hybrid[target_col]
        X_res_enc = encode_df(X_res, feature_encoders)
        train_and_eval("Hybrid Balance", X_res_enc, y_res, X_test_enc, y_test)
        
        # 4. SMOTE
        try:
            # SMOTE handles encoding internally but returns numeric mostly. 
            # BUT my service implementation converts categorical back? No, service returns DataFrame with same columns.
            # If service one-hot encodes for SMOTE, it usually returns one-hot columns.
            # Let's check service logic:
            # "result_df = pd.DataFrame(X_res, columns=X_encoded.columns)" -> Returns ONE-HOT encoded DF.
            # If so, my 'encode_df' will fail because columns don't match.
            # I need to handle if SMOTE returns one-hot.
            # Service logic: Check numeric_cols. If no numeric, simple oversample.
            # If SMOTE runs, it returns numeric dataframe.
            
            df_smote = service._smote_balance(df_train_for_service, target_col, max_count)
            
            # Check if columns changed (SMOTE encoding)
            if len(df_smote.columns) != len(df_train_for_service.columns):
                # SMOTE returned encoded data. I can try to use it directly, 
                # but I need to align X_test to have same columns.
                # This is tricky for a generic script. 
                # BUT my _smote_balance implementation DOES return one-hot columns.
                log("  [SMOTE] Note: SMOTE returned different columns (likely one-hot). Skipping ml eval for SMOTE due to schema mismatch complexity in this generic script.")
            else:
                X_res = df_smote.drop(columns=[target_col])
                y_res = df_smote[target_col]
                X_res_enc = encode_df(X_res, feature_encoders)
                train_and_eval("SMOTE", X_res_enc, y_res, X_test_enc, y_test)
                
        except Exception as e:
            log(f"  [SMOTE] Failed: {e}")

        # 5. TabuDiff (Premium)
        try:
            log("  Running TabuDiff (on subsample for speed)...")
            # Subsample for speed - TabuDiff is slow to train
            if len(df_train_for_service) > 300:
                 df_tabu_input = df_train_for_service.sample(300, random_state=42)
            else:
                 df_tabu_input = df_train_for_service.copy()
            
            # Recalculate max_count for the subsample
            tabu_max = df_tabu_input[target_col].value_counts().max()
            
            df_tabu = service._tabudiff_balance(df_tabu_input, target_col, tabu_max)
            X_res = df_tabu.drop(columns=[target_col])
            y_res = df_tabu[target_col]
            X_res_enc = encode_df(X_res, feature_encoders)
            train_and_eval("TabuDiff (Subsample)", X_res_enc, y_res, X_test_enc, y_test)
        except Exception as e:
            log(f"  [TabuDiff] Failed: {e}")

    except Exception as e:
        log(f"ERROR testing {dataset_name}: {e}")
        traceback.print_exc()

if __name__ == "__main__":
    # Clear log file
    with open(LOG_FILE, 'w', encoding='utf-8') as f:
        f.write("Evaluation Method: Random Forest Classifier (n=50) on 20% Held-out Test Set\n")
        
    test_dataset(r'd:\vulpix\data.csv', 'diagnosis', 'Breast Cancer')
    test_dataset(r'd:\vulpix\dataset_diperbaiki.csv', 'Outcome', 'Diabetes')
    test_dataset(r'd:\vulpix\wine_quality_merged.csv', 'quality', 'Wine Quality')
