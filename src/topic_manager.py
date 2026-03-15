"""
TopicMind 话题管理核心
"""
from datetime import datetime, timedelta
from typing import List, Optional, Dict, Any

from .models import Message, Topic, Session, TopicMatch
from .storage import Storage
from .llm_client import get_llm_client


class TopicManager:
    """话题管理器"""
    
    def __init__(self, storage: Optional[Storage] = None):
        self.storage = storage or Storage()
        self.llm = get_llm_client()
        self.topic_trigger_threshold = 5  # 触发话题发现的消息数阈值（MVP测试用，生产环境建议20）
    
    async def process_new_message(
        self, 
        message: Message,
        check_topic_creation: bool = True
    ) -> Optional[Topic]:
        """
        处理新消息
        
        Args:
            message: 新消息
            check_topic_creation: 是否检查创建新话题
        
        Returns:
            如果创建了新话题，返回Topic对象
        """
        # 1. 保存消息
        await self.storage.save_message(message)
        
        # 2. 更新会话消息计数
        session = await self.storage.get_session(message.session_id)
        if session:
            session.message_count = await self.storage.get_session_message_count(
                message.session_id
            )
            await self.storage.save_session(session)
        
        # 3. 检查是否需要创建新话题
        if check_topic_creation:
            should_create = await self.should_create_topic(message.session_id)
            if should_create:
                topic = await self.create_topic_from_session(message.session_id)
                return topic
        
        return None
    
    async def should_create_topic(self, session_id: str) -> bool:
        """
        判断是否应该创建新话题
        
        策略：
        1. 消息数量达到阈值
        2. 距离上次创建话题时间超过阈值
        """
        # 获取会话消息数
        message_count = await self.storage.get_session_message_count(session_id)
        
        # 策略1: 消息数量阈值
        if message_count >= self.topic_trigger_threshold:
            # 检查这些消息是否已经属于某个话题
            recent_messages = await self.storage.get_recent_messages(
                session_id=session_id,
                limit=self.topic_trigger_threshold
            )
            
            # 如果最近的消息都没有话题ID，说明需要创建新话题
            messages_without_topic = [
                m for m in recent_messages 
                if not m.topic_ids
            ]
            
            if len(messages_without_topic) >= self.topic_trigger_threshold * 0.8:
                return True
        
        return False
    
    async def create_topic_from_session(self, session_id: str) -> Topic:
        """
        从会话创建话题
        
        Args:
            session_id: 会话ID
        
        Returns:
            创建的话题
        """
        # 1. 获取最近的消息（未归类到话题的）
        recent_messages = await self.storage.get_recent_messages(
            session_id=session_id,
            limit=self.topic_trigger_threshold
        )
        
        # 过滤掉已有话题的消息
        messages_to_topic = [
            m for m in recent_messages 
            if not m.topic_ids
        ]
        
        if not messages_to_topic:
            # 如果没有消息需要归类，返回None
            return None
        
        # 2. 构建对话文本
        conversation = self._format_messages_for_topic_generation(messages_to_topic)
        
        print(f"[TopicMind] 准备生成话题，对话长度: {len(conversation)} 字符")
        print(f"[TopicMind] 对话内容预览: {conversation[:200]}...")
        
        # 3. 调用LLM生成话题元数据
        metadata = await self.llm.generate_topic_metadata(conversation)
        
        # 4. 创建话题
        topic = Topic(
            title=metadata["title"],
            summary=metadata["summary"],
            tags=metadata["tags"],
            message_ids=[m.id for m in messages_to_topic],
            message_count=len(messages_to_topic)
        )
        
        # 5. 保存话题
        await self.storage.save_topic(topic)
        
        # 6. 更新消息的话题ID
        for message in messages_to_topic:
            message.topic_ids.append(topic.id)
            await self.storage.save_message(message)
        
        # 7. 更新会话的话题列表
        session = await self.storage.get_session(session_id)
        if session and topic.id not in session.topic_ids:
            session.topic_ids.append(topic.id)
            await self.storage.save_session(session)
        
        print(f"✅ 创建新话题: {topic.title} (ID: {topic.id})")
        return topic
    
    async def find_related_topics(
        self, 
        query: str, 
        top_k: int = 3,
        score_threshold: float = 0.3
    ) -> List[TopicMatch]:
        """
        查找与查询相关的话题
        
        Args:
            query: 查询文本
            top_k: 返回的最大数量
            score_threshold: 分数阈值
        
        Returns:
            话题匹配列表
        """
        # 获取所有话题
        all_topics = await self.storage.get_all_topics()
        
        if not all_topics:
            return []
        
        # 计算匹配分数
        matches = []
        for topic in all_topics:
            score = self._calculate_match_score(query, topic)
            if score >= score_threshold:
                matches.append(TopicMatch(topic=topic, score=score))
        
        # 按分数排序
        matches.sort(key=lambda x: x.score, reverse=True)
        
        return matches[:top_k]
    
    def _calculate_match_score(self, query: str, topic: Topic) -> float:
        """
        计算查询与话题的匹配分数
        
        简化版算法：
        - 标题匹配 (权重: 0.5)
        - 标签匹配 (权重: 0.3)
        - 简介匹配 (权重: 0.2)
        """
        query_lower = query.lower()
        query_words = set(query_lower.split())
        
        score = 0.0
        
        # 1. 标题匹配 (权重: 0.5)
        title_lower = topic.title.lower()
        if query_lower in title_lower:
            score += 0.5
        else:
            title_words = set(title_lower.split())
            title_overlap = len(query_words & title_words)
            if query_words:
                score += 0.5 * (title_overlap / len(query_words))
        
        # 2. 标签匹配 (权重: 0.3)
        tag_matches = sum(
            1 for tag in topic.tags 
            if tag.lower() in query_lower or query_lower in tag.lower()
        )
        if topic.tags:
            score += 0.3 * (tag_matches / len(topic.tags))
        
        # 3. 简介匹配 (权重: 0.2)
        summary_lower = topic.summary.lower()
        summary_words = set(summary_lower.split())
        summary_overlap = len(query_words & summary_words)
        if query_words:
            score += 0.2 * (summary_overlap / len(query_words))
        
        # 4. 时间衰减因子 (最近的话题分数更高)
        if topic.last_accessed_at:
            days_since_access = (datetime.now() - topic.last_accessed_at).days
            time_decay = max(0, 1 - (days_since_access / 30))  # 30天内线性衰减
            score *= (0.8 + 0.2 * time_decay)
        
        return min(1.0, score)
    
    async def get_topic_context(
        self, 
        topic_id: str,
        max_messages: int = 10
    ) -> Dict[str, Any]:
        """
        获取话题上下文
        
        Args:
            topic_id: 话题ID
            max_messages: 最大消息数
        
        Returns:
            话题上下文信息
        """
        topic = await self.storage.get_topic(topic_id)
        if not topic:
            return None
        
        # 更新最后访问时间
        topic.last_accessed_at = datetime.now()
        topic.relevance_score = min(2.0, topic.relevance_score + 0.1)  # 增加相关度分数
        await self.storage.update_topic(topic)
        
        # 获取消息
        messages = await self.storage.get_messages(topic.message_ids)
        
        # 如果消息太多，只返回最近的
        if len(messages) > max_messages:
            messages = messages[-max_messages:]
        
        return {
            "topic": topic,
            "messages": messages,
            "summary": topic.summary
        }
    
    async def create_session(self) -> Session:
        """创建新会话"""
        session = Session()
        await self.storage.save_session(session)
        return session
    
    async def get_session(self, session_id: str) -> Optional[Session]:
        """获取会话"""
        return await self.storage.get_session(session_id)
    
    async def get_all_topics(self) -> List[Topic]:
        """获取所有话题"""
        return await self.storage.get_all_topics()
    
    def _format_messages_for_topic_generation(self, messages: List[Message]) -> str:
        """格式化消息用于话题生成"""
        lines = []
        for msg in messages:
            role = "用户" if msg.role == "user" else "AI"
            lines.append(f"{role}: {msg.content}")
        return "\n".join(lines)
    
    async def close(self):
        """关闭资源"""
        await self.storage.close()
        await self.llm.close()
