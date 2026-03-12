with open(r'd:\finall-vulpix\vulpix\.env', 'rb') as f:
    content = f.read()

if b'\r\n' in content:
    print("Found CRLF")
if b'\r' in content and b'\n' not in content:
    print("Found CR only!")

# Force LF only for Docker compatibility
new_content = content.replace(b'\r\n', b'\n').replace(b'\r', b'\n')
if content != new_content:
    with open(r'd:\finall-vulpix\vulpix\.env', 'wb') as f:
        f.write(new_content)
    print("Fixed .env line endings to LF")
else:
    print(".env line endings were already clean (or no CR found)")
