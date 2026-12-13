"""pytest 启动插件：把临时文件重定向到项目内 .tmp。

pytest 的捕获模块会在加载 conftest 之前创建临时文件；受限环境下
系统临时目录对 Python 不可写时，tempfile 会回退到当前目录，导致
backend 根目录出现 tmp* 垃圾文件。通过 `-p tests._tempdir_plugin`
在任何临时文件创建之前完成重定向。
"""

import tempfile
from pathlib import Path

_tmp_dir = Path(__file__).resolve().parent.parent / ".tmp"
_tmp_dir.mkdir(exist_ok=True)
tempfile.tempdir = str(_tmp_dir)
