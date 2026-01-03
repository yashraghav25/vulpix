# Row Extension Service

## Purpose

Dataset augmentation through bootstrapping and noise injection.

## Features

- Bootstrapping (resample with replacement)
- Gaussian noise addition for continuous features
- Controlled data augmentation
- Preserve original data distribution

## API Endpoints

### `POST /v1/extend`
Extend dataset with augmented rows.

**Request**:
```json
{
  "dataset_id": "uuid",
  "target_size": 10000,
  "method": "bootstrap",
  "noise_level": 0.1
}
```

**Response**:
```json
{
  "original_dataset_id": "uuid",
  "extended_dataset_id": "uuid",
  "original_size": 1000,
  "extended_size": 10000,
  "method": "bootstrap"
}
```

## Methods

- **bootstrap**: Random resampling with replacement
- **noise**: Add Gaussian noise to continuous features
- **hybrid**: Bootstrap + noise injection
