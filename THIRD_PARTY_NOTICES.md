# 第三方版权与依赖

本包源码采用 MIT 许可，见 `LICENSE`。`src/wechat_mcp/vendor_db.py` 由 fanyuantaier/wechatauto-replica v1.3.0.3 的 `wechatauto/db.py` 改编，保留源文件出处和 Apache-2.0 许可全文 `src/wechat_mcp/VENDOR_DB_LICENSE.txt`。

安装脚本从 Python 包源安装依赖，不把第三方轮子、微信程序或账号数据放入 ZIP。直接依赖及当前测试环境元数据：

| 包 | 当前测试版本 | 许可标识 | 用途 |
| --- | --- | --- | --- |
| mcp | 2.3.0 | MIT | MCP 协议 |
| pywechat127 | 1.9.8 | LGPL | 微信桌面自动化 |
| cryptography | 51.0.1 | Apache-2.0 OR BSD-3-Clause | 本地加密数据库读取 |
| psutil | 7.2.2 | BSD-3-Clause | 微信进程发现 |
| zstandard | 0.26.0 | BSD-3-Clause | 数据压缩格式 |
| screen-ocr | 0.7.0 | Apache-2.0 | 视觉读取备选路径 |
| numpy | 2.5.5 | BSD-3-Clause 等复合许可 | 图像处理 |
| winrt-Windows.Globalization | 4!10.0.28000.2957 | MIT | Windows OCR 语言支持 |

版本为本机测试环境观察值，安装时依赖解析可能选用更新版本及更多传递依赖。用户可在安装后运行 `.\.venv\Scripts\python.exe -m pip list` 查看实际版本，并查看该环境各包的许可文件。`pyproject.toml` 是安装依赖的权威清单。

参考来源：[pywechat127 PyPI](https://pypi.org/project/pywechat127/1.9.8/)、[screen-ocr PyPI](https://pypi.org/project/screen-ocr/)、[MCP Python SDK](https://github.com/modelcontextprotocol/python-sdk)。
