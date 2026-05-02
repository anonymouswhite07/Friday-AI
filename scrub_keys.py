import os
import re

regex = re.compile(r'nvapi-[A-Za-z0-9_\-]+')

for root, dirs, files in os.walk('.'):
    if '.git' in root or 'vosk' in root:
        continue
    for file in files:
        if file.endswith('.py'):
            filepath = os.path.join(root, file)
            try:
                with open(filepath, 'r', encoding='utf-8') as f:
                    content = f.read()
                
                if regex.search(content):
                    new_content = regex.sub('os.getenv("NVIDIA_API_KEY", "")', content)
                    with open(filepath, 'w', encoding='utf-8') as f:
                        f.write(new_content)
                    print(f"Scrubbed: {filepath}")
            except Exception as e:
                print(f"Failed {filepath}: {e}")
