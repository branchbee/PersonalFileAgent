import asyncio
import os

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

SERVER_PYTHON = r"D:\software\conda\python.exe"

SERVER_SCRIPT = r"D:\workspace\PersonalFileAgent\mcp_file_server\server.py"


async def main():

    # 1. 配置本地 MCP Server
    server_params = StdioServerParameters(
        command=SERVER_PYTHON, args=[SERVER_SCRIPT], env={**os.environ, "MYFILEMCP_ROOTS": r"D:\workspace;D:\Documents"}
    )

    # 2. 启动本地 Server 并建立 STDIO 通信
    async with stdio_client(server_params) as (read, write):

        # 3. 创建 MCP Session
        async with ClientSession(read, write) as session:

            # 4. 初始化协议
            await session.initialize()

            # 5. 获取工具列表
            tools = await session.list_tools()

            print("========== MCP Tools ==========")

            for tool in tools.tools:
                print(tool.name, tool.description)

            # 6. 调用工具
            print("========== Search Files ==========")

            result = await session.call_tool(
                "search_files", {"directory": r"D:\workspace", "keyword": "", "extension": ".py", "max_results": 10}
            )

            for item in result.content:
                if hasattr(item, "text"):
                    print(item.text)


if __name__ == "__main__":
    asyncio.run(main())
