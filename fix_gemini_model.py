"""
Script to fix Gemini model name across all services
The correct model name is 'gemini-1.5-flash-latest' not 'gemini-1.5-flash'
"""

import os
import re

# Files to update
files_to_update = [
    "d:/finall-vulpix/vulpix/services/visualization-service/src/app/core/tool_agent.py",
    "d:/finall-vulpix/vulpix/services/visualization-service/src/app/core/service.py",
    "d:/finall-vulpix/vulpix/services/row-extension/src/app/core/tool_agent.py",
    "d:/finall-vulpix/vulpix/services/outlier-detector/src/app/core/tool_agent.py",
    "d:/finall-vulpix/vulpix/services/orchestrator/src/app/api/routes.py",
    "d:/finall-vulpix/vulpix/services/imputer/src/app/core/tool_agent.py",
    "d:/finall-vulpix/vulpix/services/generator/src/app/core/tool_agent.py",
    "d:/finall-vulpix/vulpix/services/modeling/src/app/core/tool_agent.py",
    "d:/finall-vulpix/vulpix/services/column-llm-adder/src/app/core/tool_agent.py",
    "d:/finall-vulpix/vulpix/services/column-llm-adder/src/app/core/service.py",
    "d:/finall-vulpix/vulpix/services/balancing/src/app/core/tool_agent.py",
]

# Pattern to replace
old_pattern = r'model="gemini-1\.5-flash"'
new_pattern = 'model="gemini-1.5-flash-latest"'

print("Fixing Gemini model names...")
for filepath in files_to_update:
    if os.path.exists(filepath):
        with open(filepath, 'r', encoding='utf-8') as f:
            content = f.read()
        
        if 'gemini-1.5-flash"' in content:
            new_content = re.sub(old_pattern, new_pattern, content)
            with open(filepath, 'w', encoding='utf-8') as f:
                f.write(new_content)
            print(f"✅ Fixed: {filepath}")
        else:
            print(f"⏭️  Skipped: {filepath} (already correct or not found)")
    else:
        print(f"❌ Not found: {filepath}")

print("\nDone! All Gemini model names updated to 'gemini-1.5-flash-latest'")
