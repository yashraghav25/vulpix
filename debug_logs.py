import subprocess

# Dump backend logs
result = subprocess.run(
    ["docker", "logs", "vulpix-vulpix-backend-1", "--tail", "80"],
    capture_output=True, text=True, timeout=15
)
all_logs = result.stdout + "\n" + result.stderr
with open("backend_full_debug.txt", "w", encoding="utf-8") as f:
    f.write(all_logs)
print(f"Backend logs written: {len(all_logs)} chars, {len(all_logs.splitlines())} lines")
# Print last 30 lines
for line in all_logs.splitlines()[-30:]:
    print(line[:200])
