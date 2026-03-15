"""
TopicMind 数据模型
"""
from datetime import datetime
from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field
import uuid


def generate_id() -> str:
    """生成唯一ID"""
    return str(uuid.uuid4())[:8]


class Message(BaseModel):
    """消息模型"""
    id: str = Field(default_factory=generate_id)
    session_id: str
    role: str  # 'user' 或 'assistant'
    content: str
    timestamp: datetime = Field(default_factory=datetime.now)
    topic_ids: List[str] = Field(default_factory=list)
    
    class Config:
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }


class Topic(BaseModel):
    """话题模型"""
    id: str = Field(default_factory=generate_id)
    title: str
    summary: str
    tags: List[str] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=datetime.now)
    updated_at: datetime = Field(default_factory=datetime.now)
    last_accessed_at: Optional[datetime] = None
    message_ids: List[str] = Field(default_factory=list)
    message_count: int = 0
    relevance_score: float = 1.0
    
    class Config:
        json_encoders = {
            datetime: lambda v: v.isoformat() if v else None
        }


class Session(BaseModel):
    """会话模型"""
    id: str = Field(default_factory=generate_id)
    started_at: datetime = Field(default_factory=datetime.now)
    ended_at: Optional[datetime] = None
    topic_ids: List[str] = Field(default_factory=list)
    message_count: int = 0
    
    class Config:
        json_encoders = {
            datetime: lambda v: v.isoformat() if v else None
        }


class TopicMatch(BaseModel):
    """话题匹配结果"""
    topic: Topic
    score: float
    
    
class ConversationContext(BaseModel):
    """对话上下文"""
    session_id: str
    current_topic_id: Optional[str] = None
    recent_messages: List[Message] = Field(default_factory=list)
    suggested_topics: List[TopicMatch] = Field(default_factory=list)
