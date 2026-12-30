import os
import sys
from pathlib import Path
from typing import Optional

# ==================================================
# 0. 修正模块搜索路径
# 直接运行本脚本、或由 MCP 客户端按绝对路径拉起时，sys.path[0] 是
# mcp_file_server/ 而非项目根目录，会导致 `from log.logger import ...`
# 报 ModuleNotFoundError。这里把项目根目录显式加入 sys.path。
# ==================================================

_PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

from log.logger import get_logger  # noqa: E402

# mcp 2.x 起 FastMCP 更名为 MCPServer，mcp.server.fastmcp 模块已移除。
# 若需回退到 v1，把 mcp 降到 <2 并改回：
#   from mcp.server.fastmcp import FastMCP  /  mcp = FastMCP("MyFileMCP")
from mcp.server.mcpserver import MCPServer  # noqa: E402

# ==================================================
# 1. 初始化日志
# 注意：STDIO 模式下不能向 stdout 输出普通日志
# ==================================================

logger = get_logger("MyFileMCP")

# ==================================================
# 2. 初始化 MCP Server
# ==================================================

mcp_file_server = MCPServer("MyFileMCP")

# 允许访问的本地目录
# 可以通过环境变量配置多个目录，使用分号分隔
DEFAULT_ROOT = str(Path.home() / "Documents")

ROOT_DIRS = [Path(p).expanduser().resolve() for p in os.getenv("MYFILEMCP_ROOTS", DEFAULT_ROOT).split(";") if p.strip()]

MAX_READ_SIZE = 1024 * 1024  # 1 MB


# ==================================================
# 3. 路径安全校验
# ==================================================


def resolve_safe_path(path: str) -> Path:
    """解析路径，并确保路径在允许访问的目录内"""

    target = Path(path).expanduser().resolve(strict=True)

    for root in ROOT_DIRS:
        try:
            target.relative_to(root)
            return target
        except ValueError:
            continue

    raise PermissionError("不允许访问该目录")


# ==================================================
# 4. Tool 1：列出目录
# ==================================================


@mcp_file_server.tool()
def list_directory(path: str) -> list[dict]:
    """
    列出指定目录下的文件和文件夹。

    Args:
        path: 需要查询的目录路径
    """

    directory = resolve_safe_path(path)

    if not directory.is_dir():
        raise ValueError("指定路径不是目录")

    results = []

    for item in directory.iterdir():
        try:
            results.append(
                {
                    "name": item.name,
                    "path": str(item),
                    "is_directory": item.is_dir(),
                    "size": item.stat().st_size if item.is_file() else 0,
                }
            )
        except OSError:
            continue

    return results[:500]


# ==================================================
# 5. Tool 2：搜索文件
# ==================================================


@mcp_file_server.tool()
def search_files(directory: str, keyword: str, extension: Optional[str] = None, max_results: int = 100) -> list[dict]:
    """
    递归搜索文件。

    Args:
        directory: 搜索根目录
        keyword: 文件名包含的关键字
        extension: 文件扩展名，例如 .pdf
        max_results: 最大返回数量
    """

    root = resolve_safe_path(directory)

    if not root.is_dir():
        raise ValueError("搜索路径不是目录")

    if not 1 <= max_results <= 500:
        raise ValueError("max_results 必须在 1 到 500 之间")

    if extension and not extension.startswith("."):
        extension = "." + extension

    results = []

    for current, dirs, files in os.walk(root):
        # 不跟随目录符号链接
        dirs[:] = [d for d in dirs if not (Path(current) / d).is_symlink()]

        for filename in files:
            file_path = Path(current) / filename

            if keyword.lower() not in filename.lower():
                continue

            if extension and file_path.suffix.lower() != extension.lower():
                continue

            try:
                resolved = file_path.resolve(strict=True)
                resolve_safe_path(str(resolved))

                results.append({"name": filename, "path": str(resolved), "size": resolved.stat().st_size})
            except (OSError, PermissionError):
                continue

            if len(results) >= max_results:
                return results

    return results


# ==================================================
# 6. Tool 3：读取文本文件
# ==================================================


@mcp_file_server.tool()
def read_file(path: str) -> str:
    """
    读取本地文本文件。

    Args:
        path: 文件路径
    """

    file_path = resolve_safe_path(path)

    if not file_path.is_file():
        raise ValueError("不是有效文件")

    if file_path.stat().st_size > MAX_READ_SIZE:
        raise ValueError("文件超过 1MB，请先进行分块读取")

    try:
        return file_path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        raise ValueError("暂不支持读取该文件编码")


# ==================================================
# 7. Tool 4：获取文件信息
# ==================================================


@mcp_file_server.tool()
def get_file_info(path: str) -> dict:
    """
    获取文件的基本信息。

    Args:
        path: 文件路径
    """

    file_path = resolve_safe_path(path)
    stat = file_path.stat()

    return {
        "name": file_path.name,
        "path": str(file_path),
        "suffix": file_path.suffix,
        "size": stat.st_size,
        "created_time": stat.st_ctime,
        "modified_time": stat.st_mtime,
        "is_directory": file_path.is_dir(),
    }


# ==================================================
# 8. Tool 5：查找大文件
# ==================================================


@mcp_file_server.tool()
def find_large_files(directory: str, min_size_mb: int = 100, max_results: int = 100) -> list[dict]:
    """
    查找指定目录中的大文件。

    Args:
        directory: 搜索目录
        min_size_mb: 最小文件大小，单位 MB
        max_results: 最大返回数量
    """

    root = resolve_safe_path(directory)

    if not root.is_dir():
        raise ValueError("搜索路径不是目录")

    if min_size_mb < 1 or not 1 <= max_results <= 500:
        raise ValueError("参数不合法")

    threshold = min_size_mb * 1024 * 1024
    results = []

    for current, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if not (Path(current) / d).is_symlink()]

        for filename in files:
            file_path = Path(current) / filename

            try:
                safe_path = resolve_safe_path(str(file_path))
                size = safe_path.stat().st_size

                if size >= threshold:
                    results.append(
                        {
                            "name": filename,
                            "path": str(safe_path),
                            "size": size,
                            "size_mb": round(size / 1024 / 1024, 2),
                        }
                    )

            except (OSError, PermissionError):
                continue

    results.sort(key=lambda x: x["size"], reverse=True)

    return results[:max_results]


# ==================================================
# 9. 启动服务
# 直接运行本文件时生效；由 main.py 或 __main__.py 启动时不会走到这里
# ==================================================

if __name__ == "__main__":
    mcp_file_server.run(transport="stdio")
