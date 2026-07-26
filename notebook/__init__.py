from .yinxiang import YinXiangNotebook

_notebook = YinXiangNotebook()

def record_step(step: str, details: str = "", tags: list = None):
    return _notebook.record_step(step, details, tags)

def record_pitfall(problem: str, solution: str = "", tags: list = None):
    return _notebook.record_pitfall(problem, solution, tags)

def record_code(code: str, language: str = "python", description: str = "", tags: list = None):
    return _notebook.record_code(code, language, description, tags)

def record_test_result(test_name: str, result: str, details: str = "", tags: list = None):
    return _notebook.record_test_result(test_name, result, details, tags)

def save_note(title: str, content: str, category: str = "其他", tags: list = None):
    return _notebook.save_note(title, content, category, tags)