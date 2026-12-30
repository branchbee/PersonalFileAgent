from log.logger import get_logger
from mcp_file_server.server import mcp_file_server

logger = get_logger("main")

if __name__ == "__main__":
    # 测试日志输出
    logger.info("start mcp server...")
    mcp_file_server.run(transport="stdio")
