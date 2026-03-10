import os

files_to_fix = [
    r"d:\finall-vulpix\vulpix\services\visualization-service\src\app\core\tool_agent.py",
    r"d:\finall-vulpix\vulpix\services\visualization-service\src\app\core\service.py",
    r"d:\finall-vulpix\vulpix\services\row-extension\src\app\core\tool_agent.py",
    r"d:\finall-vulpix\vulpix\services\row-extension\src\app\core\service.py",
    r"d:\finall-vulpix\vulpix\services\privacy-evaluator\src\app\core\service.py",
    r"d:\finall-vulpix\vulpix\services\pii-service\src\app\core\service.py",
    r"d:\finall-vulpix\vulpix\services\outlier-detector\src\app\core\tool_agent.py",
    r"d:\finall-vulpix\vulpix\services\outlier-detector\src\app\core\service.py",
    r"d:\finall-vulpix\vulpix\services\orchestrator\src\agent\state.py",
    r"d:\finall-vulpix\vulpix\services\orchestrator\src\agent\nodes.py",
    r"d:\finall-vulpix\vulpix\services\orchestrator\src\app\api\routes.py",
    r"d:\finall-vulpix\vulpix\services\modeling\src\app\core\tool_agent.py",
    r"d:\finall-vulpix\vulpix\services\modeling\src\app\core\service.py",
    r"d:\finall-vulpix\vulpix\services\join-service\src\app\core\service.py",
    r"d:\finall-vulpix\vulpix\services\imputer\src\app\core\tool_agent.py",
    r"d:\finall-vulpix\vulpix\services\imputer\src\app\core\service.py",
    r"d:\finall-vulpix\vulpix\services\eda-service\src\app\core\service.py",
    r"d:\finall-vulpix\vulpix\services\generator\src\app\core\tool_agent.py",
    r"d:\finall-vulpix\vulpix\services\generator\src\app\core\service.py",
    r"d:\finall-vulpix\vulpix\services\data-service\src\app\api\routes.py",
    r"d:\finall-vulpix\vulpix\services\column-llm-adder\src\app\core\tool_agent.py",
    r"d:\finall-vulpix\vulpix\services\column-llm-adder\src\app\core\service.py",
    r"d:\finall-vulpix\vulpix\services\codebox\src\app\core\service.py",
    r"d:\finall-vulpix\vulpix\services\balancing\src\app\core\service.py",
    r"d:\finall-vulpix\vulpix\services\balancing\src\app\core\tool_agent.py"
]

for file_path in files_to_fix:
    if os.path.exists(file_path):
        with open(file_path, 'r', encoding='utf-8') as f:
            content = f.read()
        
        new_content = content.replace('from genuity_common.', 'from common.')
        new_content = new_content.replace('import genuity_common.', 'import common.')
        
        if content != new_content:
            with open(file_path, 'w', encoding='utf-8') as f:
                f.write(new_content)
            print(f"Fixed {file_path}")
        else:
            print(f"No changes needed for {file_path}")
    else:
        print(f"File not found: {file_path}")
