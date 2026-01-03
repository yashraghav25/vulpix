# Modeling Service

## Purpose

AutoML model training and evaluation service.

## Features

- Train classification/regression models
- Multiple algorithms (XGBoost, RandomForest, LightGBM, LogisticRegression, LinearRegression)
- Cross-validation
- Feature importance analysis
- Model persistence and versioning

## API Endpoints

### `POST /v1/train`
Train a machine learning model.

**Request**:
```json
{
  "dataset_id": "uuid",
  "target_column": "label",
  "task_type": "classification",
  "model_type": "xgboost",
  "config": {
    "n_estimators": 100,
    "max_depth": 5,
    "cv_folds": 5
  }
}
```

**Response**:
```json
{
  "model_id": "model_uuid",
  "dataset_id": "uuid",
  "model_type": "xgboost",
  "task_type": "classification",
  "metrics": {
    "accuracy": 0.95,
    "f1_score": 0.94,
    "cv_scores": [0.93, 0.95, 0.94, 0.96, 0.92]
  },
  "feature_importance": {...},
  "storage_path": "s3://..."
}
```

### `POST /v1/predict`
Make predictions with trained model.

### `GET /v1/models/{model_id}`
Get model metadata.

## Supported Models

**Classification**:
- XGBoost Classifier
- Random Forest Classifier
- LightGBM Classifier
- Logistic Regression

**Regression**:
- XGBoost Regressor
- Random Forest Regressor
- LightGBM Regressor
- Linear Regression

## Metrics

**Classification**: Accuracy, Precision, Recall, F1-Score, ROC-AUC

**Regression**: MSE, RMSE, MAE, R²
