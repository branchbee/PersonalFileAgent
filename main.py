from log.logger import get_logger

logger = get_logger("main")

if __name__ == "__main__":
    # 测试日志输出
    logger.info("info message.")
    logger.error("error message.")
    logger.bind(agent_id="agent_123", task_id="task_456", trace_id="trace").info("This is a test bound message.")
