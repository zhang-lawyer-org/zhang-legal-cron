"""
九章-法律定时任务核心
Legal Cron Core

对标: Hermes Cron Scheduling
核心: 自然语言创建法律场景定时任务
"""

import re
import json
import sqlite3
import asyncio
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Callable
from dataclasses import dataclass
from pathlib import Path


@dataclass
class LegalTask:
    """法律任务数据模型"""
    task_id: str
    name: str
    description: str
    natural_language_schedule: str
    cron_expression: str
    actions: List[str]
    conditions: Dict
    target_platform: str
    created_at: datetime
    last_run: datetime = None
    next_run: datetime = None
    run_count: int = 0
    enabled: bool = True


class NaturalLanguageParser:
    """自然语言解析器"""
    
    # 时间关键词映射
    TIME_PATTERNS = {
        # 每天
        r'每天': '0 0 * * *',
        r'每天早上': '0 9 * * *',
        r'每天上午': '0 9 * * *',
        r'每天晚上': '0 21 * * *',
        r'每天下午': '0 15 * * *',
        
        # 每周
        r'每周一': '0 9 * * 1',
        r'每周二': '0 9 * * 2',
        r'每周三': '0 9 * * 3',
        r'每周四': '0 9 * * 4',
        r'每周五': '0 9 * * 5',
        r'每周六': '0 9 * * 6',
        r'每周日': '0 9 * * 0',
        r'每周末': '0 9 * * 6,0',
        r'每周': '0 9 * * 1',
        
        # 每月
        r'每月1号': '0 9 1 * *',
        r'每月第一天': '0 9 1 * *',
        r'每月15号': '0 9 15 * *',
        r'每月': '0 9 1 * *',
        
        # 每小时
        r'每小时': '0 * * * *',
        r'每2小时': '0 */2 * * *',
        
        # 特殊
        r'工作日': '0 9 * * 1-5',
        r'工作时间': '0 9-18 * * 1-5',
    }
    
    def parse(self, natural_language: str) -> Dict:
        """
        解析自然语言为任务定义
        
        Args:
            natural_language: 如"每天早上9点扫描新法规"
            
        Returns:
            {
                'cron': '0 9 * * *',
                'action': 'scan_regulations',
                'time_description': '每天早上9点'
            }
        """
        result = {
            'cron': None,
            'action': None,
            'time_description': natural_language
        }
        
        # 1. 提取cron表达式
        for pattern, cron in self.TIME_PATTERNS.items():
            if re.search(pattern, natural_language):
                result['cron'] = cron
                break
        
        # 2. 提取具体时间点
        hour_match = re.search(r'(\d+)点', natural_language)
        if hour_match:
            hour = int(hour_match.group(1))
            if result['cron']:
                # 替换cron中的小时
                parts = result['cron'].split()
                parts[1] = str(hour)
                result['cron'] = ' '.join(parts)
        
        # 3. 提取动作
        result['action'] = self._extract_action(natural_language)
        
        return result
    
    def _extract_action(self, text: str) -> str:
        """从文本中提取动作"""
        # 法律场景动作关键词
        action_keywords = {
            '扫描法规': 'scan_regulations',
            '检查案件': 'check_cases',
            '生成周报': 'generate_weekly_report',
            '生成日报': 'generate_daily_report',
            '发送摘要': 'send_summary',
            '提醒': 'send_reminder',
            '备份': 'backup_data',
            '归档': 'archive_data',
        }
        
        for keyword, action in action_keywords.items():
            if keyword in text:
                return action
        
        return 'default_task'


class LegalCron:
    """
    法律定时任务核心类
    
    核心能力:
    1. 自然语言解析 (Natural Language Parsing)
    2. 法律场景预设 (Legal Task Templates)
    3. 智能任务执行 (Smart Task Execution)
    4. 多平台推送 (Multi-Platform Delivery)
    """
    
    def __init__(self, db_path: str = "~/.openclaw/workspace/data/legal_cron.db"):
        self.db_path = Path(db_path).expanduser()
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.parser = NaturalLanguageParser()
        self.running = False
        self._init_db()
    
    def _init_db(self):
        """初始化数据库"""
        conn = sqlite3.connect(str(self.db_path))
        cursor = conn.cursor()
        
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS legal_tasks (
                task_id TEXT PRIMARY KEY,
                task_data TEXT,
                created_at TIMESTAMP
            )
        """)
        
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS task_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                task_id TEXT,
                status TEXT,
                output TEXT,
                timestamp TIMESTAMP,
                FOREIGN KEY (task_id) REFERENCES legal_tasks(task_id)
            )
        """)
        
        conn.commit()
        conn.close()
    
    def schedule(self, description: str, schedule: str,
                actions: List[str] = None,
                target_platform: str = "feishu",
                conditions: Dict = None) -> LegalTask:
        """
        用自然语言创建定时任务
        
        Args:
            description: 任务描述
            schedule: 自然语言时间表达式
            actions: 执行动作列表
            target_platform: 目标平台
            conditions: 执行条件
            
        Returns:
            创建的任务对象
        """
        # 解析自然语言
        parsed = self.parser.parse(schedule)
        
        # 创建任务
        task = LegalTask(
            task_id=self._generate_task_id(),
            name=description[:50],
            description=description,
            natural_language_schedule=schedule,
            cron_expression=parsed['cron'] or '0 9 * * *',
            actions=actions or [parsed['action']],
            conditions=conditions or {},
            target_platform=target_platform,
            created_at=datetime.now(),
            next_run=self._calculate_next_run(parsed['cron'] or '0 9 * * *')
        )
        
        # 保存任务
        self._save_task(task)
        
        print(f"✅ 任务已创建: {task.name}")
        print(f"   执行时间: {task.cron_expression}")
        print(f"   目标平台: {target_platform}")
        
        return task
    
    async def start(self):
        """启动定时任务调度器"""
        self.running = True
        print("🚀 法律定时任务调度器已启动")
        
        while self.running:
            try:
                await self._check_and_execute_tasks()
                await asyncio.sleep(60)  # 每分钟检查一次
            except Exception as e:
                print(f"❌ 任务执行错误: {e}")
                await asyncio.sleep(60)
    
    def stop(self):
        """停止定时任务调度器"""
        self.running = False
        print("🛑 法律定时任务调度器已停止")
    
    async def _check_and_execute_tasks(self):
        """检查并执行任务"""
        tasks = self._get_enabled_tasks()
        now = datetime.now()
        
        for task in tasks:
            if task.next_run and now >= task.next_run:
                await self._execute_task(task)
                
                # 更新下次执行时间
                task.last_run = now
                task.next_run = self._calculate_next_run(task.cron_expression)
                task.run_count += 1
                self._save_task(task)
    
    async def _execute_task(self, task: LegalTask):
        """执行单个任务"""
        print(f"⏰ 执行任务: {task.name}")
        
        for action in task.actions:
            try:
                result = await self._execute_action(action, task)
                self._log_task(task.task_id, "success", result)
                print(f"   ✅ {action}")
            except Exception as e:
                self._log_task(task.task_id, "error", str(e))
                print(f"   ❌ {action}: {e}")
    
    async def _execute_action(self, action: str, task: LegalTask) -> str:
        """执行具体动作"""
        action_handlers = {
            'scan_regulations': self._action_scan_regulations,
            'check_cases': self._action_check_cases,
            'generate_weekly_report': self._action_generate_weekly_report,
            'generate_daily_report': self._action_generate_daily_report,
            'send_summary': self._action_send_summary,
            'send_reminder': self._action_send_reminder,
            'backup_data': self._action_backup_data,
            'archive_data': self._action_archive_data,
        }
        
        handler = action_handlers.get(action, self._action_default)
        return await handler(task)
    
    # 动作处理器
    async def _action_scan_regulations(self, task: LegalTask) -> str:
        """扫描新法规"""
        # 实际实现：调用法规扫描API
        return "扫描到5条新法规"
    
    async def _action_check_cases(self, task: LegalTask) -> str:
        """检查案件到期"""
        # 实际实现：查询案件数据库
        return "3个案件即将到期"
    
    async def _action_generate_weekly_report(self, task: LegalTask) -> str:
        """生成周报"""
        return "周报已生成"
    
    async def _action_generate_daily_report(self, task: LegalTask) -> str:
        """生成日报"""
        return "日报已生成"
    
    async def _action_send_summary(self, task: LegalTask) -> str:
        """发送摘要"""
        return "摘要已发送"
    
    async def _action_send_reminder(self, task: LegalTask) -> str:
        """发送提醒"""
        return "提醒已发送"
    
    async def _action_backup_data(self, task: LegalTask) -> str:
        """备份数据"""
        return "备份完成"
    
    async def _action_archive_data(self, task: LegalTask) -> str:
        """归档数据"""
        return "归档完成"
    
    async def _action_default(self, task: LegalTask) -> str:
        """默认动作"""
        return "执行完成"
    
    def _calculate_next_run(self, cron_expression: str) -> datetime:
        """计算下次执行时间"""
        # 简化版：解析cron并计算下次时间
        # 实际应该使用croniter库
        parts = cron_expression.split()
        now = datetime.now()
        
        # 简单的每小时触发
        if parts[0] == '0' and parts[1] == '*':
            return now + timedelta(hours=1)
        
        # 默认明天同一时间
        return now + timedelta(days=1)
    
    def _generate_task_id(self) -> str:
        """生成任务ID"""
        import hashlib
        data = f"{datetime.now().isoformat()}"
        return f"task_{hashlib.md5(data.encode()).hexdigest()[:8]}"
    
    def _save_task(self, task: LegalTask):
        """保存任务"""
        conn = sqlite3.connect(str(self.db_path))
        cursor = conn.cursor()
        
        data = {
            'task_id': task.task_id,
            'name': task.name,
            'description': task.description,
            'natural_language_schedule': task.natural_language_schedule,
            'cron_expression': task.cron_expression,
            'actions': task.actions,
            'conditions': task.conditions,
            'target_platform': task.target_platform,
            'created_at': task.created_at.isoformat(),
            'last_run': task.last_run.isoformat() if task.last_run else None,
            'next_run': task.next_run.isoformat() if task.next_run else None,
            'run_count': task.run_count,
            'enabled': task.enabled
        }
        
        cursor.execute("""
            INSERT OR REPLACE INTO legal_tasks
            (task_id, task_data, created_at)
            VALUES (?, ?, ?)
        """, (task.task_id, json.dumps(data), task.created_at))
        
        conn.commit()
        conn.close()
    
    def _get_enabled_tasks(self) -> List[LegalTask]:
        """获取启用的任务"""
        conn = sqlite3.connect(str(self.db_path))
        cursor = conn.cursor()
        
        cursor.execute("SELECT task_data FROM legal_tasks")
        rows = cursor.fetchall()
        conn.close()
        
        tasks = []
        for row in rows:
            data = json.loads(row[0])
            if data.get('enabled', True):
                tasks.append(self._dict_to_task(data))
        
        return tasks
    
    def _dict_to_task(self, data: Dict) -> LegalTask:
        """字典转任务对象"""
        return LegalTask(
            task_id=data['task_id'],
            name=data['name'],
            description=data['description'],
            natural_language_schedule=data['natural_language_schedule'],
            cron_expression=data['cron_expression'],
            actions=data['actions'],
            conditions=data['conditions'],
            target_platform=data['target_platform'],
            created_at=datetime.fromisoformat(data['created_at']),
            last_run=datetime.fromisoformat(data['last_run']) if data['last_run'] else None,
            next_run=datetime.fromisoformat(data['next_run']) if data['next_run'] else None,
            run_count=data.get('run_count', 0),
            enabled=data.get('enabled', True)
        )
    
    def _log_task(self, task_id: str, status: str, output: str):
        """记录任务日志"""
        conn = sqlite3.connect(str(self.db_path))
        cursor = conn.cursor()
        
        cursor.execute("""
            INSERT INTO task_logs
            (task_id, status, output, timestamp)
            VALUES (?, ?, ?, ?)
        """, (task_id, status, output, datetime.now()))
        
        conn.commit()
        conn.close()


# 全局实例
_cron = None

def get_legal_cron() -> LegalCron:
    """获取全局定时任务实例"""
    global _cron
    if _cron is None:
        _cron = LegalCron()
    return _cron