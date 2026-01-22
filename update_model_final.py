"""
Script to fix Gemini model name to 'gemini-2.0-flash' (Verified available)
"""

import os
import re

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

# Matches any gemini model name in the quote
old_pattern = r'model="gemini-[^"]+"'
new_pattern = 'model="gemini-2.0-flash"'

print("Updating to gemini-2.0-flash...")
for filepath in files_to_update:
    if os.path.exists(filepath):
        with open(filepath, 'r', encoding='utf-8') as f:
            content = f.read()
        
        # Replace the entire model="..." string
        if 'chatgooglegenerativeai' in content.lower():
            new_content = re.sub(old_pattern, new_pattern, content)
            if new_content != content:
                with open(filepath, 'w', encoding='utf-8') as f:
                    f.write(new_content)
                print(f"✅ Updated: {os.path.basename(filepath)}")
            else:
                print(f"⏭️  No change needed: {os.path.basename(filepath)}")
    else:
        print(f"❌ Not found: {filepath}")
