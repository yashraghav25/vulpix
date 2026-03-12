import io
import pandas as pd
from typing import Union
import logging

logger = logging.getLogger(__name__)

def load_dataframe_from_content(content: bytes, filename: str = "", **kwargs) -> pd.DataFrame:
    """
    Intelligently load a pandas DataFrame from byte content by detecting the file type.
    Supports .csv, .parquet, .xlsx, .xls
    """
    if not filename:
        # Fallback to CSV if no filename provided
        return pd.read_csv(io.BytesIO(content), **kwargs)
    
    ext = filename.split('.')[-1].lower() if '.' in filename else ''
    
    try:
        if ext == 'csv':
            return pd.read_csv(io.BytesIO(content), **kwargs)
        elif ext == 'parquet':
            # Note: read_parquet might not support nrows, but we'll pass it anyway; pandas handles it or errors helpfully
            return pd.read_parquet(io.BytesIO(content), **kwargs)
        elif ext in ['xlsx', 'xls']:
            return pd.read_excel(io.BytesIO(content), **kwargs)
        else:
            # Fallback based on magic bytes or just try CSV
            try:
                return pd.read_csv(io.BytesIO(content), **kwargs)
            except:
                try:
                    return pd.read_parquet(io.BytesIO(content), **kwargs)
                except:
                    return pd.read_excel(io.BytesIO(content), **kwargs)
    except Exception as e:
        raise ValueError(f"Failed to parse dataset ({filename}): {e}")
