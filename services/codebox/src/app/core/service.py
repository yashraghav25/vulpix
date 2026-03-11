import os
import io
import json
import uuid
import tempfile
import logging
import requests
import pandas as pd
import docker
import tarfile
from common.data_utils import load_dataframe_from_content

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
            
            df = load_dataframe_from_content(resp.content, request.dataset_url)
            
            # 2. Extract Schema Metadata for LLM
            logger.info(f"Extracting schema metadata from raw dataframe: {df.shape} shape")
            columns = list(df.columns)
            shape = df.shape
            dtypes = df.dtypes.astype(str).to_dict()
            missing_counts = df.isna().sum().to_dict()
            
            # Get first 20 rows of raw data to show to LLM
            head_data = df.head(20).to_string()
            
            prompt = f"""You are Vulpix, an expert, precision-driven AI Data Scientist. Your task is to fulfill the user's request by writing a Python script.
User Request: "{request.user_specification}"

The data is located at '/tmp/input.csv'. You must read it, perform the requested operations, and save the result exactly to '/tmp/output.csv'.

## SECURITY RULES (ABSOLUTE — NEVER VIOLATE)
- You may ONLY read from `/tmp/input.csv` and write to `/tmp/output.csv`. Do NOT access any other file paths.
- You are FORBIDDEN from importing or using: `os`, `subprocess`, `sys`, `socket`, `shutil`, `pathlib`, `importlib`, `ctypes`, `multiprocessing`, `threading`, `http`, `urllib`, `requests`, `ftplib`, `smtplib`, `webbrowser`, `code`, `exec`, `eval`, `compile`, `__import__`.
- Do NOT execute shell commands, access environment variables, or make network calls of any kind.
- Do NOT use `open()` on any path other than `/tmp/input.csv` (read) and `/tmp/output.csv` (write).
- ALLOWED libraries: `pandas`, `numpy`, `scikit-learn`, `scipy`, `statsmodels`, `math`, `json`, `re`, `collections`, `itertools`, `functools`, `datetime`, `string`, `copy`, `warnings`.

## DATASET CONTEXT (RAW UNPROCESSED DATA)
The dataset in `/tmp/input.csv` is RAW and completely UNPROCESSED.
- It may contain missing values (NaNs).
- It may contain raw categorical strings.
- Continuous numerical columns are NOT scaled.
You MUST write all necessary preprocessing logic (e.g., NaN imputation, mapping/encoding, scaling) inside your script *if* your specific mathematical operation requires it. You must ensure the final `/tmp/output.csv` you produce is a clean, complete dataset containing your analytical transformations alongside the rest of the unmodified records.

## STATISTICAL REASONING
If the user's request involves statistical calculations, correlations, or inferences (e.g., Pearson, ANOVA, T-Test), the code you write MUST actively contain distribution validation logic (e.g., skewness bounds, variance checks) and adaptively fallback to robust/non-parametric alternatives (e.g., Spearman correlation, Kruskal-Wallis) if standard assumptions are violated. DO NOT blindly apply arbitrary statistics.

## PROGRAMMING RULES
- If you are normalizing or modifying numpy arrays/pandas views, NEVER use in-place operations (like `weights /= weights.sum()`). Those arrays are often read-only views. ALWAYS use reassignment (like `weights = weights / weights.sum()`) or explicitly cast `.copy()`.
- Do NOT use matplotlib, plt.show(), or generate plots.
- Just write raw Python code. Do not wrap it in markdown block ```python ```. The string you return will be executed directly as a script.

## Dataset info:
- Shape: {shape}
- Columns: {columns}
- Data Types: {dtypes}
- Missing Values Tracker: {missing_counts}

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

            # --- AST SECURITY SCANNER (Zero-Trust) ---
            import ast
            blocked_modules = {'os', 'sys', 'subprocess', 'shlex', 'pty', 'socket', 'urllib', 'requests', 'http', 'ftplib', 'telnetlib'}
            dangerous_builtins = {'eval', 'exec', 'open', '__import__', 'compile', 'globals', 'locals'}
            
            try:
                tree = ast.parse(script_code)
                for node in ast.walk(tree):
                    if isinstance(node, ast.Import):
                        for alias in node.names:
                            if alias.name.split('.')[0] in blocked_modules:
                                raise ValueError(f"Security: Import of blocked module '{alias.name}' is prohibited.")
                    elif isinstance(node, ast.ImportFrom):
                        if node.module and node.module.split('.')[0] in blocked_modules:
                            raise ValueError(f"Security: Import from blocked module '{node.module}' is prohibited.")
                    elif isinstance(node, ast.Call):
                        if isinstance(node.func, ast.Name):
                            if node.func.id in dangerous_builtins:
                                raise ValueError(f"Security: Execution of dangerous builtin '{node.func.id}' is prohibited.")
            except SyntaxError as e:
                logger.error(f"Syntax Error in LLM code: {e}")
                return {"error": f"LLM generated invalid Python syntax: {e}"}
            except ValueError as ve:
                logger.error(f"Codebox AST Security Block: {ve}")
                return {"error": str(ve)}

            # 4. Execute Code Securely in Docker via Tarball Injection
            container = None
            try:
                # Start a detached sleeper container
                logger.info("Starting isolated runtime container")
                container = self.docker_client.containers.run(
                    "vulpix/python-genuity-runtime:latest",
                    command=["sh", "-c", "sleep 60"],
                    detach=True,
                    network_mode="none",
                    mem_limit="1g",
                    cpu_quota=50000,
                    cpu_period=100000,
                    pids_limit=50
                )
                
                # Create a tarball in memory for injection
                tar_stream = io.BytesIO()
                with tarfile.open(fileobj=tar_stream, mode='w') as tar:
                    # Add CSV
                    csv_bytes = df.to_csv(index=False).encode('utf-8')
                    tarinfo_csv = tarfile.TarInfo(name="input.csv")
                    tarinfo_csv.size = len(csv_bytes)
                    tar.addfile(tarinfo_csv, io.BytesIO(csv_bytes))
                    
                    # Add Script
                    script_bytes = script_code.encode('utf-8')
                    tarinfo_script = tarfile.TarInfo(name="script.py")
                    tarinfo_script.size = len(script_bytes)
                    tar.addfile(tarinfo_script, io.BytesIO(script_bytes))
                    
                tar_stream.seek(0)
                
                logger.info(f"Archiving injected Python script ({len(script_bytes)} bytes)")
                
                # Push files to /tmp inside the container
                logger.info("Injecting tarball directly into isolated container's /tmp directory via Docker API")
                container.put_archive("/tmp", tar_stream)
                
                # Execute the script
                logger.info("Container filesystem prepped. Invoking detached exec_run for /tmp/script.py")
                exit_code, output = container.exec_run(["sh", "-c", "timeout 60s python /tmp/script.py"])
                
                logger.info(f"Code execution finished with exit code {exit_code}")
                if exit_code != 0:
                    err_msg = output.decode('utf-8') if isinstance(output, bytes) else str(output)
                    logger.error(f"Container script failed: {err_msg}")
                    return {"error": f"Code execution failed: {err_msg}"}
                
                # Retrieve the generated output
                logger.info("Extracting /tmp/output.csv tarball from container filesystem")
                try:
                    bits, stat = container.get_archive("/tmp/output.csv")
                    out_tar_stream = io.BytesIO(b"".join(bits))
                    logger.info("Parsing extracted bytecode into Pandas DataFrame")
                    with tarfile.open(fileobj=out_tar_stream, mode='r') as tar:
                        f = tar.extractfile("output.csv")
                        df_out = load_dataframe_from_content(f.read(), "output.csv")
                except docker.errors.NotFound:
                    return {"error": "Script executed successfully but did not produce /tmp/output.csv"}
                except Exception as map_err:
                    return {"error": f"Failed to parse output.csv from container: {map_err}"}
                    
            except Exception as outer_err:
                logger.error(f"Container manipulation failed: {outer_err}")
                return {"error": f"Runtime container failure: {outer_err}"}
            finally:
                if container:
                    try:
                        container.remove(force=True)
                    except Exception:
                        pass
            
            # 5. Output Verification
            logger.info("Verifying generated output schema")
            df_final = df_out

            # Fill any remaining NaNs safely
            for col in df_final.columns:
                if df_final[col].isna().any():
                    if pd.api.types.is_numeric_dtype(df_final[col]):
                        df_final[col] = df_final[col].fillna(df_final[col].median())
                    else:
                        df_final[col] = df_final[col].fillna(df_final[col].mode()[0] if not df_final[col].mode().empty else "Unknown")
            
            # 6. Output Uploading
            logger.info("Uploading final synthetic/modified dataset to GCS via DataService")
            csv_data = df_final.to_csv(index=False)
            
            # The Data Service /upload endpoint expects Form data mapping 'data' to the CSV string, not a file upload
            upload_resp = requests.post(
                f"{self.data_service_url}/upload",
                data={
                    "user_id": request.user_id,
                    "data": csv_data,
                    "filename": "codebox_output.csv"
                }
            )
            
            logger.info(f"DataService upload status: {upload_resp.status_code}")
            upload_resp.raise_for_status()
            upload_data = upload_resp.json()
            new_dataset_url = upload_data.get("dataset_url", upload_data.get("url"))
            dataset_id = upload_data.get("dataset_id")
            logger.info(f"Upload complete. Dataset ID: {dataset_id}")
            
            head_final = df_final.head(20).to_json(orient='records')
            
            # 7. Construct standard response format
            logger.info("Generation cycle complete. Returning unified response to orchestrator.")
            return {
                "summary": f"Codebox processed your request: '{request.user_specification}'. Output dataset has {len(df_final)} rows and {len(df_final.columns)} columns.",
                "datasets": {
                    "codebox_output": {
                        "dataset_id": dataset_id,
                        "url": new_dataset_url,
                        "name": "Codebox Output Dataset",
                        "tool_name": "process_codebox",
                        "description": "Processed dataset from Codebox custom execution"
                    }
                },
                "trace": [f"Executed Python Code:\n```python\n{script_code}\n```"],
                "rows": json.loads(head_final)
            }
            
        except Exception as e:
            logger.exception("Codebox process failed")
            return {"error": str(e)}
