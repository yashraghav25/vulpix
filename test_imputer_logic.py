import pandas as pd
import numpy as np
from genuity import TabularPreprocessor, TabularPostprocessor

def test_imputation():
    # Build a controlled dataframe with numeric and categorical NaNs
    df = pd.DataFrame({
        "numeric_col": [1, 2, np.nan, 4, 5],
        "cat_col": ["A", "B", np.nan, "B", "A"],
        "brand": ["Nike", "Adidas", np.nan, "Puma", pd.NA]
    })
    
    print("--- ORIGINAL ---")
    print(df)
    print("\nMissing:\n", df.isna().sum())

    # 1. Preprocess
    p = TabularPreprocessor(imputation_strategy="auto", verbose=False)
    res = p.fit_transform(df)
    pre = res["preprocessed"]
    
    # Needs to be saved to load postprocessor!
    p.save("test_preprocessor.pkl")
    
    print("\n--- PREPROCESSED ---")
    print(pre.head())

    # 2. Postprocess
    pp = TabularPostprocessor("test_preprocessor.pkl", verbose=False)
    try:
         decoded = pp.inverse_transform_modified_data(pre)
    except:
         decoded = pp.inverse_transform(pre)

    print("\n--- DECODED ---")
    print(decoded)
    print("\nDecoded Missing:\n", decoded.isna().sum())
    
    for col in decoded.columns:
        print(f"\nExplicit Unique {col}:", decoded[col].unique().tolist())

if __name__ == "__main__":
    test_imputation()
