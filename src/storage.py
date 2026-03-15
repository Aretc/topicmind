"""
TopicMind 存储层 - SQLite实现
"""
import json
import aiosqlite
from datetime import datetime
from typing import List, Optional
from pathlib import Path

from .models import Message, Topic, Session


class Storage:
    """数据存储类"""
    
    def __init__(self, db_path: str = "data/topicmind.db"):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._conn: Optional[aiosqlite.Connection] = None
    
    async def connect(self):
        """连接数据库"""
        if self._conn is None:
            self._conn = await aiosqlite.connect(self.db_path)
            await self._create_tables()
        return self._conn
    
    async def close(self):
        """关闭连接"""
        if self._conn:
            await self._conn.close()
            self._conn = None
    
    async def _create_tables(self):
        """创建数据表"""
        await self._conn.execute("""
            CREATE TABLE IF NOT EXISTS topics (
                id TEXT PRIMARY KEY,
                title TEXT NOT NULL,
                summary TEXT NOT NULL,
                tags TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                last_accessed_at TEXT,
                message_ids TEXT NOT NULL,
                message_count INTEGER DEFAULT 0,
                relevance_score REAL DEFAULT 1.0
            )
        """)
        
        await self._conn.execute("""
            CREATE TABLE IF NOT EXISTS messages (
                id TEXT PRIMARY KEY,
                session_id TEXT NOT NULL,
                role TEXT NOT NULL,
                content TEXT NOT NULL,
                timestamp TEXT NOT NULL,
                topic_ids TEXT
            )
        """)
        
        await self._conn.execute("""
            CREATE TABLE IF NOT EXISTS sessions (
                id TEXT PRIMARY KEY,
                started_at TEXT NOT NULL,
                ended_at TEXT,
                topic_ids TEXT,
                message_count INTEGER DEFAULT 0
            )
        """)
        
        await self._conn.commit()
    
    # Topic 操作
    async def save_topic(self, topic: Topic) -> None:
        """保存话题"""
        conn = await self.connect()
        await conn.execute(
            """
            INSERT OR REPLACE INTO topics 
            (id, title, summary, tags, created_at, updated_at, last_accessed_at, 
             message_ids, message_count, relevance_score)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                topic.id,
                topic.title,
                topic.summary,
                json.dumps(topic.tags),
                topic.created_at.isoformat(),
                topic.updated_at.isoformat(),
                topic.last_accessed_at.isoformat() if topic.last_accessed_at else None,
                json.dumps(topic.message_ids),
                topic.message_count,
                topic.relevance_score
            )
        )
        await conn.commit()
    
    async def get_topic(self, topic_id: str) -> Optional[Topic]:
        """获取话题"""
        conn = await self.connect()
        async with conn.execute(
            "SELECT * FROM topics WHERE id = ?", (topic_id,)
        ) as cursor:
            row = await cursor.fetchone()
            if row:
                return self._row_to_topic(row)
            return None
    
    async def get_all_topics(self) -> List[Topic]:
        """获取所有话题"""
        conn = await self.connect()
        topics = []
        async with conn.execute(
            "SELECT * FROM topics ORDER BY updated_at DESC"
        ) as cursor:
            async for row in cursor:
                topics.append(self._row_to_topic(row))
        return topics
    
    async def update_topic(self, topic: Topic) -> None:
        """更新话题"""
        topic.updated_at = datetime.now()
        await self.save_topic(topic)
    
    async def delete_topic(self, topic_id: str) -> None:
        """删除话题"""
        conn = await self.connect()
        await conn.execute("DELETE FROM topics WHERE id = ?", (topic_id,))
        await conn.commit()
    
    # Message 操作
    async def save_message(self, message: Message) -> None:
        """保存消息"""
        conn = await self.connect()
        await conn.execute(
            """
            INSERT OR REPLACE INTO messages 
            (id, session_id, role, content, timestamp, topic_ids)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                message.id,
                message.session_id,
                message.role,
                message.content,
                message.timestamp.isoformat(),
                json.dumps(message.topic_ids) if message.topic_ids else None
            )
        )
        await conn.commit()
    
    async def get_message(self, message_id: str) -> Optional[Message]:
        """获取消息"""
        conn = await self.connect()
        async with conn.execute(
            "SELECT * FROM messages WHERE id = ?", (message_id,)
        ) as cursor:
            row = await cursor.fetchone()
            if row:
                return self._row_to_message(row)
            return None
    
    async def get_messages(self, message_ids: List[str]) -> List[Message]:
        """批量获取消息"""
        if not message_ids:
            return []
        
        conn = await self.connect()
        messages = []
        placeholders = ','.join('?' * len(message_ids))
        async with conn.execute(
            f"SELECT * FROM messages WHERE id IN ({placeholders}) ORDER BY timestamp",
            message_ids
        ) as cursor:
            async for row in cursor:
                messages.append(self._row_to_message(row))
        return messages
    
    async def get_recent_messages(
        self, 
        session_id: Optional[str] = None,
        limit: int = 20
    ) -> List[Message]:
        """获取最近的消息"""
        conn = await self.connect()
        messages = []
        
        if session_id:
            async with conn.execute(
                """
                SELECT * FROM messages 
                WHERE session_id = ? 
                ORDER BY timestamp DESC 
                LIMIT ?
                """,
                (session_id, limit)
            ) as cursor:
                async for row in cursor:
                    messages.append(self._row_to_message(row))
        else:
            async with conn.execute(
                """
                SELECT * FROM messages 
                ORDER BY timestamp DESC 
                LIMIT ?
                """,
                (limit,)
            ) as cursor:
                async for row in cursor:
                    messages.append(self._row_to_message(row))
        
        # 按时间正序返回
        return list(reversed(messages))
    
    async def get_session_message_count(self, session_id: str) -> int:
        """获取会话消息数量"""
        conn = await self.connect()
        async with conn.execute(
            "SELECT COUNT(*) FROM messages WHERE session_id = ?",
            (session_id,)
        ) as cursor:
            row = await cursor.fetchone()
            return row[0] if row else 0
    
    # Session 操作
    async def save_session(self, session: Session) -> None:
        """保存会话"""
        conn = await self.connect()
        await conn.execute(
            """
            INSERT OR REPLACE INTO sessions 
            (id, started_at, ended_at, topic_ids, message_count)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                session.id,
                session.started_at.isoformat(),
                session.ended_at.isoformat() if session.ended_at else None,
                json.dumps(session.topic_ids) if session.topic_ids else None,
                session.message_count
            )
        )
        await conn.commit()
    
    async def get_session(self, session_id: str) -> Optional[Session]:
        """获取会话"""
        conn = await self.connect()
        async with conn.execute(
            "SELECT * FROM sessions WHERE id = ?", (session_id,)
        ) as cursor:
            row = await cursor.fetchone()
            if row:
                return self._row_to_session(row)
            return None
    
    # 辅助方法
    def _row_to_topic(self, row) -> Topic:
        """数据库行转Topic对象"""
        return Topic(
            id=row[0],
            title=row[1],
            summary=row[2],
            tags=json.loads(row[3]),
            created_at=datetime.fromisoformat(row[4]),
            updated_at=datetime.fromisoformat(row[5]),
            last_accessed_at=datetime.fromisoformat(row[6]) if row[6] else None,
            message_ids=json.loads(row[7]),
            message_count=row[8],
            relevance_score=row[9]
        )
    
    def _row_to_message(self, row) -> Message:
        """数据库行转Message对象"""
        return Message(
            id=row[0],
            session_id=row[1],
            role=row[2],
            content=row[3],
            timestamp=datetime.fromisoformat(row[4]),
            topic_ids=json.loads(row[5]) if row[5] else []
        )
    
    def _row_to_session(self, row) -> Session:
        """数据库行转Session对象"""
        return Session(
            id=row[0],
            started_at=datetime.fromisoformat(row[1]),
            ended_at=datetime.fromisoformat(row[2]) if row[2] else None,
            topic_ids=json.loads(row[3]) if row[3] else [],
            message_count=row[4]
        )
