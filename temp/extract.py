import os
path = r"e:\ReqTestAutoAgent\docs\interview_prep_test_dev_engineer.md"
os.makedirs(os.path.dirname(path), exist_ok=True)
with open(r"e:\ReqTestAutoAgent\temp\build_doc.py", "r", encoding="utf-8") as f:
    content = f.read()
marker = 'content = r"""'
start = content.find(marker)
end = content.rfind('"""')
if start > 0 and end > start:
    doc = content[start+len(marker):end]
    with open(path, "w", encoding="utf-8") as out:
        out.write(doc)
    print(f"Written: {len(doc)} chars, {doc.count(chr(10))} lines")
else:
    print(f"Markers not found: start={start}, end={end}")
