"""Debug password validation"""
import sys
sys.path.insert(0, '.')
from utils.validators import validate_password, ValidationError
import re

pw = 'Test@456'
print(f'Testing: {pw}')
print(f'Length: {len(pw)}')
special_re = r"[!@#$%^&*()_+\-=\[\]{};:\"\\|,.<>/?]"
print(f'Has lower: {bool(re.search(r"[a-z]", pw))}')
print(f'Has upper: {bool(re.search(r"[A-Z]", pw))}')
print(f'Has digit: {bool(re.search(r"[0-9]", pw))}')
print(f'Has special: {bool(re.search(special_re, pw))}')
print(f'Unique: {len(set(pw))}')
try:
    result = validate_password(pw, 'test')
    print(f'Result: {result}')
except ValidationError as e:
    print(f'ValidationError: {e}')
except Exception as e:
    print(f'Other error: {type(e).__name__}: {e}')