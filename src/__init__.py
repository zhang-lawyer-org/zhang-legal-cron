"""
九章-法律定时任务
Legal Cron

核心能力:
- 自然语言解析
- 法律场景预设
- 智能任务执行

对标: Hermes Cron Scheduling
"""

from .legal_cron import LegalCron, LegalTask, NaturalLanguageParser, get_legal_cron

__version__ = "1.0.0"
__all__ = ["LegalCron", "LegalTask", "NaturalLanguageParser", "get_legal_cron"]
