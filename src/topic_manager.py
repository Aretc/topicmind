"""
TopicMind 话题管理核心
"""
import re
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
        score_threshold: float = 0.1
    ) -> List[TopicMatch]:
        """
        查找与查询相关的话题
        
        Args:
            query: 查询文本
            top_k: 返回的最大数量
            score_threshold: 分数阈值（降低阈值以提高召回率）
        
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
    
    def _extract_keywords(self, text: str) -> set:
        """
        从文本中提取关键词
        支持中英文，过滤掉常见的停用词
        """
        # 转换为小写
        text = text.lower()
        
        # 中文常用停用词
        stop_words = {'的', '了', '在', '是', '我', '有', '和', '就', '不', '人', 
                      '都', '一', '一个', '上', '也', '很', '到', '说', '要', '去',
                      '你', '会', '着', '没有', '看', '好', '自己', '这', '那', '我们',
                      '可以', '这个', '那个', '继续', '讨论', '话题', '关于', '什么',
                      '怎么', '如何', '为什么', '哪里', '谁', '多少', '还是', '或者',
                      'the', 'a', 'an', 'is', 'are', 'was', 'were', 'be', 'been',
                      'being', 'have', 'has', 'had', 'do', 'does', 'did', 'will',
                      'would', 'could', 'should', 'may', 'might', 'must', 'shall',
                      'can', 'need', 'dare', 'ought', 'used', 'to', 'of', 'in',
                      'for', 'on', 'with', 'at', 'by', 'from', 'as', 'into',
                      'through', 'during', 'before', 'after', 'above', 'below',
                      'between', 'under', 'and', 'but', 'or', 'yet', 'so', 'if',
                      'because', 'although', 'though', 'while', 'where', 'when',
                      'that', 'which', 'who', 'whom', 'whose', 'what', 'this',
                      'these', 'those', 'i', 'you', 'he', 'she', 'it', 'we', 'they'}
        
        # 提取中文字符和英文单词
        # 匹配中文字符
        chinese_chars = re.findall(r'[\u4e00-\u9fff]', text)
        # 匹配英文单词
        english_words = re.findall(r'[a-zA-Z]+', text)
        
        # 合并所有关键词
        all_words = chinese_chars + english_words
        
        # 过滤停用词并返回集合
        return set(w for w in all_words if w not in stop_words and len(w) >= 1)
    
    def _calculate_match_score(self, query: str, topic: Topic) -> float:
        """
        计算查询与话题的匹配分数
        
        改进版算法：
        - 标题匹配 (权重: 0.5)
        - 标签匹配 (权重: 0.3)  
        - 简介匹配 (权重: 0.2)
        - 支持中英文关键词匹配
        """
        query_lower = query.lower()
        query_keywords = self._extract_keywords(query)
        
        score = 0.0
        
        # 1. 标题匹配 (权重: 0.5)
        title_lower = topic.title.lower()
        if query_lower in title_lower:
            # 完全包含查询字符串，给予高分
            score += 0.5
        else:
            title_keywords = self._extract_keywords(topic.title)
            if query_keywords and title_keywords:
                # 计算关键词重叠率
                overlap = len(query_keywords & title_keywords)
                score += 0.5 * (overlap / max(len(query_keywords), len(title_keywords)))
        
        # 2. 标签匹配 (权重: 0.3)
        if topic.tags:
            tag_matches = 0
            for tag in topic.tags:
                tag_lower = tag.lower()
                # 标签完全匹配或包含关系
                if tag_lower in query_lower or query_lower in tag_lower:
                    tag_matches += 1
                else:
                    # 关键词匹配
                    tag_keywords = self._extract_keywords(tag)
                    if query_keywords and tag_keywords:
                        if query_keywords & tag_keywords:
                            tag_matches += 0.5
            
            score += 0.3 * (tag_matches / len(topic.tags))
        
        # 3. 简介匹配 (权重: 0.2)
        summary_lower = topic.summary.lower()
        if query_lower in summary_lower:
            score += 0.2
        else:
            summary_keywords = self._extract_keywords(topic.summary)
            if query_keywords and summary_keywords:
                overlap = len(query_keywords & summary_keywords)
                score += 0.2 * (overlap / max(len(query_keywords), 1))
        
        # 4. 时间衰减因子 (最近的话题分数更高)
        if topic.last_accessed_at:
            days_since_access = (datetime.now() - topic.last_accessed_at).days
            time_decay = max(0, 1 - (days_since_access / 30))  # 30天内线性衰减
            score *= (0.8 + 0.2 * time_decay)
        else:
            # 从未访问过的话题给予基础分数 boost
            score *= 0.95
        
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
