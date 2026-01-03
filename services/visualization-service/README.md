# Visualization Service

## Purpose

Automated chart generation and data visualization service.

## Features

- Automatic chart type selection based on data types
- Multiple chart types (histograms, scatter, correlation heatmaps, box plots, etc.)
- Statistical plots (KDE, distributions, Q-Q plots)
- Interactive plots (plotly) and static (matplotlib/seaborn)
- Export to PNG, SVG, HTML

## API Endpoints

### `POST /v1/visualize`
Generate visualization for dataset.

**Request**:
```json
{
  "dataset_id": "uuid",
  "chart_type": "auto",
  "columns": ["age", "income"],
  "config": {
    "title": "Age vs Income Distribution",
    "output_format": "png",
    "interactive": false
  }
}
```

**Response**:
```json
{
  "visualization_id": "viz_uuid",
  "chart_type": "scatter",
  "storage_path": "s3://...",
  "preview_url": "https://..."
}
```

### `GET /v1/visualizations/{viz_id}`
Get visualization metadata and download link.

## Supported Chart Types

**Univariate**:
- `histogram` - Distribution of single variable
- `kde` - Kernel density estimate
- `boxplot` - Box and whisker plot
- `violin` - Violin plot

**Bivariate**:
- `scatter` - Scatter plot for two continuous variables
- `line` - Line plot (for time series)
- `bar` - Bar chart for categorical

**Multivariate**:
- `correlation` - Correlation heatmap
- `pairplot` - Pairwise scatter plots
- `parallel_coordinates` - Parallel coordinates plot

**Statistical**:
- `qq_plot` - Quantile-quantile plot
- `distribution_comparison` - Compare distributions
