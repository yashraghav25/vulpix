"""
Quick audit script to check if all services populate summary and trace in their responses
"""

SERVICES = {
    "balancing": {"endpoint": "/v1/balance", "response_class": "BalanceResponse"},
    "imputer": {"endpoint": "/v1/impute", "response_class": "ImputeResponse"},
    "outlier-detector": {"endpoint": "/v1/detect", "response_class": "OutlierResponse"},
    "generator": {"endpoints": ["/v1/train", "/v1/sample"], "response_classes": ["TrainResponse", "SampleResponse"]},
   "modeling": {"endpoints": ["/v1/train", "/v1/predict"], "response_classes": ["TrainResponse", "PredictResponse"]},
    "column-llm-adder": {"endpoint": "/v1/add-column", "response_class": "AddColumnResponse"},
    "row-extension": {"endpoint": "/v1/extend", "response_class": "ExtendResponse"},
    "visualization-service": {"endpoint": "/v1/visualize", "response_class": "VisualizationResponse"},
    "profile-service": {"endpoint": "/v1/profile", "response_class": "ProfileResponse"},
    "privacy-evaluator": {"endpoint": "/v1/evaluate", "response_class": "EvaluationResponse"}
}

# For each service, I need to check:
# 1. Does the Pydantic Response schema have summary and trace fields?
# 2. Does the route actually populate them when returning the response?

print("Services to audit:")
for service_name in SERVICES.keys():
    print(f"  - {service_name}")
