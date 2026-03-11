import os
import ast
import re

SERVICES_DIR = r"d:\finall-vulpix\vulpix\services"
ORCH_DIR = r"d:\finall-vulpix\vulpix\services\orchestrator\src\agent"
OUTPUT_FILE = r"C:\Users\SHIVANSH\.gemini\antigravity\brain\b9eb3de6-0abd-4bbf-baa9-6c405ee03652\llm_prompts_audit.md"

def extract_prompts():
    docs = ["# LLM Prompts Audit\n"]
    
    for root, _, files in os.walk(SERVICES_DIR):
        for file in files:
            if file.endswith('.py'):
                path = os.path.join(root, file)
                try:
                    with open(path, 'r', encoding='utf-8') as f:
                        content = f.read()
                        
                    # Find all get_llm or LLM instantiations
                    llm_matches = re.findall(r'def get_llm.*?return None', content, re.DOTALL)
                    llm_matches += re.findall(r'def get_consultant_llm.*?(?:raise ValueError|return user_prompt)', content, re.DOTALL)
                    if not llm_matches:
                        # try looking for ChatOpenAI / ChatGoogleGenerativeAI
                        llm_iter = re.finditer(r'(?:ChatOpenAI|ChatGoogleGenerativeAI)\(.*?\)', content, re.DOTALL)
                        llm_matches = [m.group() for m in llm_iter]
                        
                    # Find all prompt strings via regex for robustness against AST parse issues
                    prompt_matches = re.finditer(r'([A-Z_]*PROMPT|prompt)\s*=\s*(f?\"\"\"[\s\S]*?\"\"\"|\"[^\"]*\")', content)
                    
                    if prompt_matches or llm_matches:
                        pm_list = list(prompt_matches)
                        
                        if pm_list or llm_matches:
                            rel_path = os.path.relpath(path, r"d:\finall-vulpix\vulpix")
                            docs.append(f"## {rel_path}\n")
                            
                            if llm_matches:
                                docs.append("### LLM Configuration\n```python\n")
                                for m in llm_matches:
                                    docs.append(m.strip() + "\n")
                                docs.append("```\n")
                                
                            if pm_list:
                                docs.append("### Prompts\n")
                                for m in pm_list:
                                    name = m.group(1)
                                    val = m.group(2)
                                    # Get line number for rough estimate
                                    line_no = content[:m.start()].count('\n') + 1
                                    docs.append(f"**Line {line_no} (`{name}`)**:\n```text\n{val}\n```\n")
                except Exception as e:
                    print(f"Error on {path}: {e}")
                    
    with open(OUTPUT_FILE, 'w', encoding='utf-8') as f:
        f.write("\n".join(docs))

if __name__ == "__main__":
    extract_prompts()
    print("Done")
