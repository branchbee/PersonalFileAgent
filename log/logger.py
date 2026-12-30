import logging
import json
import os
from pathlib import Path
from datetime import datetime
from logging.handlers import TimedRotatingFileHandler


class ContextFilter(logging.Filter):
    """补充日志上下文信息"""

    def filter(self, record):
        for field in ("agent_id", "task_id", "trace_id"):
            if not hasattr(record, field):
                setattr(record, field, "-")
        return True


class JsonFormatter(logging.Formatter):
    """JSON 格式日志"""

    def format(self, record):
        data = {
            "time": datetime.fromtimestamp(record.created).astimezone().isoformat(timespec="milliseconds"),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "file": record.filename,
            "line": record.lineno,
            "agent_id": record.agent_id,
            "task_id": record.task_id,
            "trace_id": record.trace_id,
        }

        if record.exc_info:
            data["exception"] = self.formatException(record.exc_info)

        return json.dumps(data, ensure_ascii=False)


class AgentLogger(logging.LoggerAdapter):
    """支持 Agent 上下文的 Logger"""

    def bind(self, **kwargs):
        """绑定任务上下文"""
        extra = {**self.extra, **kwargs}
        return AgentLogger(self.logger, extra)

    def process(self, msg, kwargs):
        kwargs["extra"] = {**self.extra, **kwargs.get("extra", {})}
        return msg, kwargs


def get_logger(
    name="PersonalAgent",
    level=logging.DEBUG,
    log_dir="output/logs",
    json_format=False,
    console=True,
):
    """
    创建日志实例

    Args:
        name: Logger 名称
        level: 日志级别
        log_dir: 日志目录
        json_format: 是否使用 JSON 格式
        console: 是否输出到控制台
    """

    logger = logging.getLogger(name)
    logger.setLevel(level)
    logger.propagate = False

    # 防止重复添加 Handler
    if not getattr(logger, "_agent_initialized", False):

        Path(log_dir).mkdir(parents=True, exist_ok=True)

        formatter = (
            JsonFormatter()
            if json_format
            else logging.Formatter(
                "%(asctime)s | %(levelname)-8s | "
                "%(name)s | %(message)s "
                "| agent=%(agent_id)s "
                "| task=%(task_id)s "
                "| trace=%(trace_id)s",
                datefmt="%Y-%m-%d %H:%M:%S",
            )
        )

        # 上下文过滤器
        context_filter = ContextFilter()

        # 文件日志：每天切割一次，保留 30 天
        file_handler = TimedRotatingFileHandler(
            filename=os.path.join(log_dir, "app.log"),
            when="midnight",
            interval=1,
            backupCount=30,
            encoding="utf-8",
        )
        file_handler.setLevel(level)
        file_handler.setFormatter(formatter)
        file_handler.addFilter(context_filter)

        logger.addHandler(file_handler)

        # 控制台日志
        if console:
            console_handler = logging.StreamHandler()
            console_handler.setLevel(level)
            console_handler.setFormatter(formatter)
            console_handler.addFilter(context_filter)
            logger.addHandler(console_handler)

        logger._agent_initialized = True

    return AgentLogger(logger, {})


# 默认全局日志实例
logger = get_logger()


if __name__ == "__main__":
    # 测试日志输出
    logger.info("This is an info message.")
    logger.error("This is an error message.")
    logger.bind(agent_id="agent_123", task_id="task_456", trace_id="trace_789").info("This is a bound info message.")
