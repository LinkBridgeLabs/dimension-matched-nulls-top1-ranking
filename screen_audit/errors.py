"""Localized user-input errors with English messages for Python callers."""


class InputError(ValueError):
    def __init__(self, english, chinese):
        super().__init__(english)
        self.chinese = chinese

    def __reduce__(self):
        return type(self), (str(self), self.chinese)


def localized_error(error, lang):
    if lang == "en":
        return str(error)
    if isinstance(error, InputError):
        return error.chinese
    if isinstance(error, FileNotFoundError):
        return f"找不到文件 {error.filename!r}，请检查路径。"
    if isinstance(error, PermissionError):
        return f"没有权限读取 {error.filename!r}。"
    if isinstance(error, IsADirectoryError):
        return f"{error.filename!r} 是目录，请提供文件路径。"
    if isinstance(error, UnicodeDecodeError):
        return f"无法按 UTF-8 解码输入文件（字节位置 {error.start}）。"
    return f"无法处理输入，详细信息：{error}"
