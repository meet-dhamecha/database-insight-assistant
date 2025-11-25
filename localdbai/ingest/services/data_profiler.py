import pandas as pd
import numpy as np
from typing import Dict, Any, List

def generate_profile(df: pd.DataFrame) -> Dict[str, Any]:
    """
    Generates a comprehensive statistical profile of the DataFrame.
    """
    if df.empty:
        return {"error": "Empty table"}

    profile = {
        "rows": len(df),
        "columns": len(df.columns),
        "memory_usage_mb": round(df.memory_usage(deep=True).sum() / 1024 / 1024, 2),
        "columns_stats": {},
        "correlations": {},
        "missing_cells": int(df.isna().sum().sum()),
        "missing_cells_pct": round((df.isna().sum().sum() / (df.shape[0] * df.shape[1])) * 100, 2),
        "duplicate_rows": int(df.duplicated().sum()),
        "duplicate_rows_pct": round((df.duplicated().sum() / len(df)) * 100, 2),
    }

    # Column-level analysis
    for col in df.columns:
        col_stats = {
            "dtype": str(df[col].dtype),
            "missing": int(df[col].isna().sum()),
            "missing_pct": round((df[col].isna().sum() / len(df)) * 100, 2),
            "unique": int(df[col].nunique()),
            "unique_pct": round((df[col].nunique() / len(df)) * 100, 2),
        }

        if pd.api.types.is_numeric_dtype(df[col]):
            desc = df[col].describe()
            col_stats.update({
                "mean": round(desc['mean'], 2),
                "std": round(desc['std'], 2),
                "min": desc['min'],
                "max": desc['max'],
                "zeros": int((df[col] == 0).sum()),
                "negative": int((df[col] < 0).sum()),
            })
            # Simple outlier detection (IQR)
            Q1 = df[col].quantile(0.25)
            Q3 = df[col].quantile(0.75)
            IQR = Q3 - Q1
            outliers = ((df[col] < (Q1 - 1.5 * IQR)) | (df[col] > (Q3 + 1.5 * IQR))).sum()
            col_stats["outliers"] = int(outliers)
        
        profile["columns_stats"][col] = col_stats

    # Correlation matrix (numerical only)
    numeric_df = df.select_dtypes(include=[np.number])
    if not numeric_df.empty and len(numeric_df.columns) > 1:
        corr = numeric_df.corr().round(2)
        # Convert to a serializable format (list of dicts or nested dict)
        # We'll store high correlations (> 0.7 or < -0.7) specifically
        high_corrs = []
        for i in range(len(corr.columns)):
            for j in range(i):
                val = corr.iloc[i, j]
                if abs(val) > 0.7:
                    high_corrs.append({
                        "col1": corr.columns[i],
                        "col2": corr.columns[j],
                        "correlation": val
                    })
        profile["high_correlations"] = high_corrs

    return profile

def assess_quality(profile: Dict[str, Any]) -> Dict[str, Any]:
    """
    Calculates a quality score (0-100) and generates a textual summary of issues.
    """
    issues = []
    score = 100

    # 1. Missing Values
    missing_pct = profile.get("missing_cells_pct", 0)
    if missing_pct > 0:
        score -= min(missing_pct, 20) # Max penalty 20
        issues.append(f"Overall {missing_pct}% missing data.")
    
    for col, stats in profile.get("columns_stats", {}).items():
        if stats["missing_pct"] > 10:
            issues.append(f"Column '{col}' has {stats['missing_pct']}% missing values.")
            score -= 2
        
        if stats.get("outliers", 0) > 0:
            outlier_pct = (stats["outliers"] / profile["rows"]) * 100
            if outlier_pct > 5:
                issues.append(f"Column '{col}' has high outlier count ({stats['outliers']} rows).")
                score -= 2

    # 2. Duplicates
    dup_pct = profile.get("duplicate_rows_pct", 0)
    if dup_pct > 0:
        score -= min(dup_pct * 2, 20) # High penalty for duplicates
        issues.append(f"Contains {dup_pct}% duplicate rows.")

    # 3. Data Types (heuristic)
    # (Can be expanded: e.g., object column that looks like a date)

    return {
        "score": max(0, round(score)),
        "issues": issues,
        "summary": f"Data Quality Score: {max(0, round(score))}/100. " + " ".join(issues[:5])
    }
