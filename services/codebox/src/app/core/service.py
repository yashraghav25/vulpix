import os
import io
import json
import uuid
import tempfile
import logging
import requests
import pandas as pd
import docker

from src.app.models.schemas import ProcessRequest

logger = logging.getLogger(__name__)

# Try to load OpenAI; if unavailable codebox might fail unless GEMINI is used, but user requested OPENAI
from langchain_openai import ChatOpenAI

def get_llm():
    openai_key = os.getenv("OPENAI_API_KEY")
    if openai_key:
        return ChatOpenAI(model="gpt-4o", openai_api_key=openai_key, temperature=0.1)
    raise ValueError("OPENAI_API_KEY not set")

class CodeboxService:
    def __init__(self):
        self.data_service_url = os.getenv("DATA_SERVICE_URL", "http://data-service:8009/v1")
        self.llm = get_llm()
        
        try:
            self.docker_client = docker.from_env()
        except:
            logger.warning("Docker daemon not accessible. Code execution will fail.")

    def process(self, request: ProcessRequest) -> dict:
        try:
            # 1. Download dataset 
            logger.info(f"Downloading dataset from {request.dataset_url}")
            resp = requests.get(request.dataset_url, timeout=60)
            resp.raise_for_status()
            
            df = pd.read_csv(io.BytesIO(resp.content))
            
            # 2. Preprocess (using Genuity)
            from genuity.data_processor import TabularPreprocessor, TabularPostprocessor
            preprocessor = TabularPreprocessor()
            pre_output = preprocessor.fit_transform(df)
            df_preprocessed = pre_output["preprocessed"]
            
            # 3. Formulate Prompt for LLM
            columns = list(df_preprocessed.columns)
            shape = df_preprocessed.shape
            
            # Get first 20 rows of preprocessed data to show to LLM
            head_data = df_preprocessed.head(20).to_string()
            
            prompt = f"""You are an advanced python data scientist. Your task is to fulfill the user's request.
User Request: "{request.user_specification}"

The data is located at '/data/input.csv'. You must read it, perform the requested operations, and save the result to '/data/output.csv'.
Do NOT use matplotlib, plt.show(), or generate plots unless saving them to a file (but for this task we just need a processed tabular dataset).
Just write raw Python code. Do not wrap it in markdown block ```python ```. The string you return will be executed directly as a script.

Dataset info:
- Shape: {shape}
- Columns: {columns}

First 20 rows:
{head_data}
"""

            logger.info("Calling LLM to generate script")
            llm_res = self.llm.invoke(prompt)
            script_code = llm_res.content.strip()
            
            # Remove markdown formatting if LLM includes it despite instructions
            if script_code.startswith("```python"):
                script_code = script_code[9:]
            if script_code.startswith("```"):
                script_code = script_code[3:]
            if script_code.endswith("```"):
                script_code = script_code[:-3]
            
            script_code = script_code.strip()
            
            logger.info(f"Generated script:\n{script_code}")

            # 4. Execute Code Securely in Docker
            with tempfile.TemporaryDirectory() as temp_dir:
                # Save input data to temp dir
                input_path = os.path.join(temp_dir, "input.csv")
                df_preprocessed.to_csv(input_path, index=False)
                
                # Save script 
                script_path = os.path.join(temp_dir, "script.py")
                with open(script_path, "w") as f:
                    f.write(script_code)
                    
                # Run docker container
                logger.info(f"Running docker container with mounted path: {temp_dir} with network_mode=none")
                try:
                    container = self.docker_client.containers.run(
                        "vulpix/python-genuity-runtime:latest",
                        command="python /data/script.py",
                        volumes={temp_dir: {'bind': '/data', 'mode': 'rw'}},
                        remove=True,
                        network_mode="none",
                        stderr=True,
                        stdout=True
                    )
                    logger.info(f"Docker output: {container.decode('utf-8')}")
                except docker.errors.ContainerError as e:
                    logger.error(f"Container failed: {e.stderr.decode('utf-8')}")
                    return {"error": f"Code execution failed: {e.stderr.decode('utf-8')}"}
                    
                # Read output
                output_path = os.path.join(temp_dir, "output.csv")
                if not os.path.exists(output_path):
                    return {"error": "Script executed but did not produce output.csv"}
                    
                df_out = pd.read_csv(output_path)
            
            # 5. Postprocess (Genuity)
            logger.info("Postprocessing dataset")
            postprocessor = TabularPostprocessor(preprocessor_object=preprocessor)
            try:
                df_final = postprocessor.inverse_transform_modified_data(df_out)
            except Exception as e:
                logger.warning(f"Postprocessing failed: {e}, falling back to raw output")
                df_final = df_out

            # Fill any remaining NaNs safely
            for col in df_final.columns:
                if df_final[col].isna().any():
                    if pd.api.types.is_numeric_dtype(df_final[col]):
                        df_final[col] = df_final[col].fillna(df_final[col].median())
                    else:
                        df_final[col] = df_final[col].fillna(df_final[col].mode()[0] if not df_final[col].mode().empty else "Unknown")
            
            # 6. Output Uploading
            logger.info("Uploading result to data service")
            csv_buffer = io.BytesIO()
            df_final.to_csv(csv_buffer, index=False)
            csv_buffer.seek(0)
            
            upload_resp = requests.post(
                f"{self.data_service_url}/upload",
                files={"file": ("codebox_output.csv", csv_buffer, "text/csv")},
                data={"user_id": request.user_id, "source": "codebox_tool"}
            )
            upload_resp.raise_for_status()
            upload_data = upload_resp.json()
            new_dataset_url = upload_data.get("url")
            dataset_id = upload_data.get("dataset_id")
            
            head_final = df_final.head(20).to_json(orient='records')
            
            # 7. Construct standard response format
            return {
                "summary": f"Codebox successfully executed custom python logic for task: '{request.user_specification}'",
                "datasets": {
                    "codebox_output": {
                        "dataset_id": dataset_id,
                        "url": new_dataset_url,
                        "tool_name": "process_codebox",
                        "description": "Processed dataset from Codebox custom execution"
                    }
                },
                "rows": json.loads(head_final)
            }
            
        except Exception as e:
            logger.exception("Codebox process failed")
            return {"error": str(e)}
