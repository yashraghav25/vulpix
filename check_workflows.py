import json
from collections import Counter

try:
    with open(r'd:\finall-vulpix\vulpix\workflows.json', 'r', encoding='utf-8') as f:
        data = json.load(f)
        
    with open(r'd:\finall-vulpix\vulpix\tool_stats.txt', 'w', encoding='utf-8') as f:
        f.write(f"Total Workflows: {len(data)}\n\n")
        tools = [step.get('tool_name') for item in data for step in item.get('workflow', [])]
        for tool, count in Counter(tools).most_common():
            f.write(f"{tool}: {count}\n")
except Exception as e:
    print(f"Error parsing JSON: {e}")
