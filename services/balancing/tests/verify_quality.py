import sys
import os
import pandas as pd
import numpy as np
import logging

# Setup logging
logging.basicConfig(level=logging.INFO, format='%(message)s')
logger = logging.getLogger("QualityAudit")

# Add src to path
sys.path.append(os.path.join(os.path.dirname(__file__), '..', 'src'))
from app.core.service import BalancingService

def audit_strategy(service, df, target, strategy, dataset_url="raw/wine_quality_merged.csv"):
    logger.info(f"\n--- Auditing Strategy: {strategy.upper()} ---")
    
    try:
        # Mocking upload to just return the df for inspection
        captured_df = None
        def mock_upload(df_out, *args, **kwargs):
            nonlocal captured_df
            captured_df = df_out.copy()
            return {'dataset_id': 'audit', 'dataset_url': 'audit_url', 'summary': 'Audit Complete'}
        
        # Inject mock
        service._upload_result = mock_upload
        
        # Run Balance
        service.balance_dataset(dataset_url, "audit_user", target, strategy)
        
        if captured_df is None:
            logger.error(f"❌ FAIL: No DataFrame returned for {strategy}")
            return
            
        # --- QUALITY CHECKS ---
        
        # 1. Balance Check
        counts = captured_df[target].value_counts()
        min_c = counts.min()
        max_c = counts.max()
        is_balanced = (max_c - min_c) <= 1 # Allow off-by-one for odd numbers
        
        balance_status = "✅ PERFECT" if is_balanced else f"⚠️ VARIED ({min_c} to {max_c})"
        if strategy == "simple_undersample" and min_c == 0:
             balance_status = "❌ FAIL (0 samples)"

        # 2. Data Integrity (NaNs)
        nans = captured_df.isna().sum().sum()
        nan_status = "✅ CLEAN (0 NaNs)" if nans == 0 else f"❌ DIRTY ({nans} NaNs)"
        
        # 3. Row Count
        row_status = f"{len(captured_df)} rows"
        
        # 4. Feature Check (did we lose columns?)
        col_diff = len(df.columns) - len(captured_df.columns)
        col_status = "✅ MATCH" if col_diff == 0 else f"⚠️ CHANGED ({col_diff})"

        # Report
        logger.info(f"Output Quality Report for {strategy}:")
        logger.info(f"  Balance:      {balance_status}")
        logger.info(f"  Integrity:    {nan_status}")
        logger.info(f"  Volume:       {row_status} (Original: {len(df)})")
        logger.info(f"  Schema:       {col_status}")
        
    except Exception as e:
        logger.error(f"❌ CRITICAL FAIL: Strategy crashed. Error: {e}")

def run_audit():
    # Load Real Data (Wine Quality is good for regression/classification mix)
    # We will treat 'quality' as categorical target
    data_path = r"d:\vulpix\wine_quality_merged.csv"
    if not os.path.exists(data_path):
        logger.error(f"Data file not found at {data_path}")
        return

    df = pd.read_csv(data_path)
    target = 'quality'
    
    # Ensure target is string for categorical balancing logic
    df[target] = df[target].astype(str)

    logger.info(f"loaded data: {len(df)} rows. Target: '{target}'")
    
    service = BalancingService()
    # Mock download to return local df
    service._download_dataset = lambda url: df.copy()

    strategies = [
        "simple_oversample",
        "simple_undersample",
        "hybrid",
        "smote",
        "tabudiff"
    ]

    for strat in strategies:
        audit_strategy(service, df, target, strat)

if __name__ == "__main__":
    run_audit()
