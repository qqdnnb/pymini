"""文件对象：open() 返回的东西。

用宿主文件句柄实现，方法名与 Python 一致：
read / readline / readlines / write / writelines / flush / close / seek / tell / closed，
并且支持 with 与逐行遍历。
"""

from __future__ import annotations


class PyFile:
    __slots__ = ("path", "mode", "encoding", "_handle")

    def __init__(self, path, mode="r", encoding="utf-8"):
        self.path = path
        self.mode = mode
        self.encoding = encoding
        self._handle = open(path, mode, encoding=None if "b" in mode else encoding)

    # ------------------------------------------------------------ 属性
    @property
    def name(self):
        return self.path

    @property
    def closed(self):
        return self._handle.closed

    # ------------------------------------------------------------ 读
    def read(self, size=-1):
        if size is None or size < 0:
            return self._handle.read()
        return self._handle.read(size)

    def readline(self, size=-1):
        if size is None or size < 0:
            return self._handle.readline()
        return self._handle.readline(size)

    def readlines(self, hint=-1):
        return self._handle.readlines() if hint is None or hint < 0 else self._handle.readlines(hint)

    # ------------------------------------------------------------ 写
    def write(self, text):
        return self._handle.write(text)

    def writelines(self, lines):
        return self._handle.writelines(lines)

    def flush(self):
        return self._handle.flush()

    def close(self):
        return self._handle.close()

    def seek(self, offset, whence=0):
        return self._handle.seek(offset, whence)

    def tell(self):
        return self._handle.tell()

    # ------------------------------------------------------------ 协议
    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        self._handle.close()
        return False

    def __iter__(self):
        return self

    def __next__(self):
        line = self._handle.readline()
        if line == "":
            raise StopIteration
        return line

    def __repr__(self):
        return f"<file {self.path!r} mode {self.mode!r}>"
