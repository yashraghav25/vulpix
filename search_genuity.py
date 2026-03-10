import os

search_dir = r"d:\finall-vulpix\vulpix"
query = "genuity_common"

results = []
for root, dirs, files in os.walk(search_dir):
    if 'node_modules' in dirs:
        dirs.remove('node_modules')
    if '.git' in dirs:
        dirs.remove('.git')
        
    for file in files:
        if file.endswith('.py') or file.endswith('.js') or file.endswith('.ts') or file.endswith('.tsx') or file == 'Dockerfile' or file == 'docker-compose.yml' or file == 'requirements.txt':
            path = os.path.join(root, file)
            try:
                with open(path, 'r', encoding='utf-8', errors='ignore') as f:
                    for i, line in enumerate(f):
                        if query in line:
                            results.append(f"{path}:{i+1}:{line.strip()}")
            except:
                pass

if results:
    print("\n".join(results))
else:
    print("No residual genuity_common found.")
