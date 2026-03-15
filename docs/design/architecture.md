# TopicMind 架构设计

## 系统架构图

```
┌─────────────────────────────────────────────────────────────────┐
│                        用户交互层                                │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────────────────┐  │
│  │   Web UI    │  │   CLI       │  │   API                   │  │
│  └──────┬──────┘  └──────┬──────┘  └───────────┬─────────────┘  │
└─────────┼────────────────┼─────────────────────┼────────────────┘
          │                │                     │
          └────────────────┴─────────────────────┘
                            │
                            ▼
┌─────────────────────────────────────────────────────────────────┐
│                        主Agent层                                 │
│  ┌─────────────────────────────────────────────────────────┐    │
│  │  Main Agent                                              │    │
│  │  ├── 对话处理                                            │    │
│  │  ├── 上下文管理                                          │    │
│  │  └── 调用Sub-Agents                                      │    │
│  └─────────────────────────────────────────────────────────┘    │
└───────────────────────────┬─────────────────────────────────────┘
                            │
            ┌───────────────┼───────────────┐
            ▼               ▼               ▼
┌─────────────────┐ ┌─────────────────┐ ┌─────────────────┐
│  Topic检索Agent  │ │  Message检索Agent│ │ Topic生成Agent  │
│  ─────────────  │ │  ─────────────  │ │  ─────────────  │
│  • 匹配相关话题  │ │  • 获取消息内容  │ │  • 发现新话题    │
│  • 计算相似度   │ │  • 向量检索     │ │  • 生成元数据    │
│  • 推荐排序     │ │  • 内容总结     │ │  • 更新话题      │
└────────┬────────┘ └────────┬────────┘ └────────┬────────┘
         │                   │                   │
         └───────────────────┴───────────────────┘
                             │
                             ▼
┌─────────────────────────────────────────────────────────────────┐
│                        数据存储层                                │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────────────────┐  │
│  │  Topic Store│  │ Message Store│  │  Vector Store           │  │
│  │  (SQLite/   │  │ (SQLite/     │  │  (可选: Chroma/         │  │
│  │   PostgreSQL)│  │  PostgreSQL) │  │   Pinecone)             │  │
│  └─────────────┘  └─────────────┘  └─────────────────────────┘  │
└─────────────────────────────────────────────────────────────────┘
```

## 核心模块设计

### 1. Topic Manager (话题管理器)

```python
class TopicManager:
    """核心话题管理类"""
    
    def __init__(self, storage, llm_client):
        self.storage = storage
        self.llm = llm_client
        self.topic_retrieval_agent = TopicRetrievalAgent()
        self.topic_generation_agent = TopicGenerationAgent()
    
    async def process_new_message(self, message: Message) -> Optional[Topic]:
        """处理新消息，决定是否需要创建/更新话题"""
        # 1. 检查是否触发话题发现
        if await self.should_create_topic(message):
            # 2. 获取最近的消息
            recent_messages = await self.get_recent_messages(limit=20)
            # 3. 生成新话题
            topic = await self.topic_generation_agent.generate(recent_messages)
            # 4. 保存话题
            await self.storage.save_topic(topic)
            return topic
        
        # 5. 否则尝试关联到现有话题
        await self.associate_with_existing_topics(message)
        return None
    
    async def find_related_topics(self, query: str, top_k: int = 3) -> List[Topic]:
        """查找与查询相关的话题"""
        return await self.topic_retrieval_agent.search(query, top_k)
    
    async def should_create_topic(self, message: Message) -> bool:
        """智能判断是否应该创建新话题"""
        # 策略1: 消息数量阈值
        recent_count = await self.get_recent_message_count()
        if recent_count >= 20:
            return True
        
        # 策略2: 内容变化度检测
        if await self.detect_topic_shift():
            return True
        
        # 策略3: 时间间隔
        if await self.is_long_time_gap():
            return True
        
        return False
```

### 2. Sub-Agent 设计

#### 2.1 Topic Retrieval Agent

```python
class TopicRetrievalAgent:
    """负责从用户输入匹配相关话题"""
    
    async def search(self, query: str, top_k: int = 3) -> List[TopicMatch]:
        """
        多维度匹配话题:
        1. 标题相似度 (权重: 0.4)
        2. 简介相似度 (权重: 0.3)
        3. 标签匹配 (权重: 0.2)
        4. 时间衰减 (权重: 0.1)
        """
        all_topics = await self.storage.get_all_topics()
        
        matches = []
        for topic in all_topics:
            score = self.calculate_match_score(query, topic)
            if score > 0.5:  # 阈值
                matches.append(TopicMatch(topic=topic, score=score))
        
        # 按分数排序，返回top_k
        matches.sort(key=lambda x: x.score, reverse=True)
        return matches[:top_k]
    
    def calculate_match_score(self, query: str, topic: Topic) -> float:
        """计算查询与话题的匹配分数"""
        # 使用LLM或向量相似度计算
        title_sim = self.similarity(query, topic.title)
        summary_sim = self.similarity(query, topic.summary)
        tag_match = len(set(query.split()) & set(topic.tags)) / len(topic.tags)
        time_decay = self.time_decay_score(topic.lastAccessedAt)
        
        return (0.4 * title_sim + 
                0.3 * summary_sim + 
                0.2 * tag_match + 
                0.1 * time_decay)
```

#### 2.2 Topic Generation Agent

```python
class TopicGenerationAgent:
    """负责从消息生成话题元数据"""
    
    async def generate(self, messages: List[Message]) -> Topic:
        """生成话题元数据"""
        # 构建prompt
        prompt = self.build_generation_prompt(messages)
        
        # 调用LLM生成
        response = await self.llm.complete(prompt)
        
        # 解析响应
        metadata = self.parse_topic_metadata(response)
        
        return Topic(
            id=generate_uuid(),
            title=metadata['title'],
            summary=metadata['summary'],
            tags=metadata['tags'],
            messageIds=[m.id for m in messages],
            messageCount=len(messages),
            createdAt=now(),
            updatedAt=now(),
            lastAccessedAt=now(),
            relevanceScore=1.0
        )
    
    def build_generation_prompt(self, messages: List[Message]) -> str:
        """构建话题生成prompt"""
        conversation = self.format_messages(messages)
        
        return f"""
请分析以下对话，提取话题信息：

对话内容：
{conversation}

请生成以下信息（JSON格式）：
{{
    "title": "话题标题（10字以内）",
    "summary": "话题简介（50字以内）",
    "tags": ["标签1", "标签2", "标签3"]
}}

要求：
- 标题简洁明了，能概括核心主题
- 简介包含讨论的主要内容和结论
- 标签3-5个，涵盖技术领域、主题类型等维度
"""
```

#### 2.3 Message Retrieval Agent

```python
class MessageRetrievalAgent:
    """负责深入Topic获取具体消息内容"""
    
    async def retrieve(
        self, 
        topic_id: str, 
        query: str,
        max_messages: int = 10
    ) -> RetrievalResult:
        """检索话题中的相关消息"""
        
        # 1. 获取话题下的所有消息ID
        topic = await self.storage.get_topic(topic_id)
        message_ids = topic.messageIds
        
        # 2. 获取消息内容
        messages = await self.storage.get_messages(message_ids)
        
        # 3. 如果消息太多，进行筛选
        if len(messages) > max_messages:
            messages = await self.filter_relevant_messages(
                messages, query, max_messages
            )
        
        # 4. 总结关键信息
        summary = await self.summarize_messages(messages, query)
        
        return RetrievalResult(
            messages=messages,
            summary=summary,
            topic_id=topic_id
        )
    
    async def filter_relevant_messages(
        self, 
        messages: List[Message], 
        query: str,
        max_count: int
    ) -> List[Message]:
        """筛选最相关的消息"""
        # 使用向量相似度或LLM相关性评分
        scored_messages = []
        for msg in messages:
            score = await self.calculate_relevance(msg, query)
            scored_messages.append((msg, score))
        
        # 按分数排序，取前max_count个
        scored_messages.sort(key=lambda x: x[1], reverse=True)
        return [m for m, _ in scored_messages[:max_count]]
```

### 3. 存储层设计

```python
class TopicStorage:
    """话题存储接口"""
    
    async def save_topic(self, topic: Topic) -> None:
        """保存话题"""
        pass
    
    async def get_topic(self, topic_id: str) -> Optional[Topic]:
        """获取话题"""
        pass
    
    async def get_all_topics(self) -> List[Topic]:
        """获取所有话题"""
        pass
    
    async def update_topic(self, topic: Topic) -> None:
        """更新话题"""
        pass
    
    async def delete_topic(self, topic_id: str) -> None:
        """删除话题"""
        pass
    
    async def search_topics_by_tag(self, tag: str) -> List[Topic]:
        """按标签搜索话题"""
        pass

class MessageStorage:
    """消息存储接口"""
    
    async def save_message(self, message: Message) -> None:
        """保存消息"""
        pass
    
    async def get_message(self, message_id: str) -> Optional[Message]:
        """获取消息"""
        pass
    
    async def get_messages(self, message_ids: List[str]) -> List[Message]:
        """批量获取消息"""
        pass
    
    async def get_recent_messages(
        self, 
        limit: int = 20,
        before: Optional[datetime] = None
    ) -> List[Message]:
        """获取最近的消息"""
        pass
```

## 数据流图

### 场景1: 新对话开始

```
用户输入: "我们继续讨论那个AI记忆的项目"
    │
    ▼
┌─────────────────┐
│  Main Agent     │
│  接收输入       │
└────────┬────────┘
         │
         ▼
┌─────────────────────────┐
│ 调用Topic Retrieval Agent│
│ 查询: "AI记忆项目"       │
└────────┬────────────────┘
         │
         ▼
┌─────────────────────────┐
│ 返回匹配话题:            │
│ 1. AI话题记忆系统设计 (0.92)│
│ 2. 长期记忆方案调研 (0.75)  │
└────────┬────────────────┘
         │
         ▼
┌─────────────────────────┐
│ Main Agent询问用户:      │
│ "是否继续讨论'AI话题记忆  │
│  系统设计'?"             │
└────────┬────────────────┘
         │
    ┌────┴────┐
    ▼         ▼
  是          否
    │         │
    ▼         ▼
┌─────────────────┐  ┌─────────────────┐
│ 调用Message     │  │ 继续当前对话    │
│ Retrieval Agent │  │ (不加载历史)    │
│ 获取相关消息    │  │                 │
└────────┬────────┘  └─────────────────┘
         │
         ▼
┌─────────────────────────┐
│ 返回消息摘要:            │
│ "上次讨论了分层记忆架构、  │
│  Sub-Agent设计..."       │
└────────┬────────────────┘
         │
         ▼
┌─────────────────────────┐
│ Main Agent整合上下文     │
│ 生成回复                 │
└─────────────────────────┘
```

### 场景2: 话题自动发现

```
消息累积 (20条)
    │
    ▼
┌─────────────────────────┐
│ Topic Manager           │
│ 检测到触发条件          │
└────────┬────────────────┘
         │
         ▼
┌─────────────────────────┐
│ 调用Topic Generation    │
│ Agent                   │
└────────┬────────────────┘
         │
         ▼
┌─────────────────────────┐
│ LLM分析20条消息         │
│ 生成:                   │
│ - 标题: "AI记忆架构设计" │
│ - 简介: "讨论了..."      │
│ - 标签: ["AI", "架构"]   │
└────────┬────────────────┘
         │
         ▼
┌─────────────────────────┐
│ 保存新Topic             │
│ 更新Message-Topic关联   │
└─────────────────────────┘
```

## API设计

### REST API

```
POST /api/v1/topics/search
请求:
{
    "query": "AI记忆项目",
    "top_k": 3
}
响应:
{
    "topics": [
        {
            "id": "topic_001",
            "title": "AI话题记忆系统设计",
            "summary": "讨论了分层记忆架构、Sub-Agent设计...",
            "tags": ["AI", "架构设计", "记忆系统"],
            "message_count": 25,
            "last_accessed": "2026-03-15T10:30:00Z",
            "relevance_score": 0.92
        }
    ]
}

GET /api/v1/topics/{topic_id}/messages
响应:
{
    "topic_id": "topic_001",
    "messages": [
        {
            "id": "msg_001",
            "role": "user",
            "content": "...",
            "timestamp": "2026-03-15T10:00:00Z"
        }
    ],
    "summary": "关键讨论点: ..."
}

POST /api/v1/messages
请求:
{
    "session_id": "session_001",
    "role": "user",
    "content": "用户消息内容"
}
响应:
{
    "message_id": "msg_002",
    "topic_created": {
        "id": "topic_002",
        "title": "新话题"
    }
}
```

## 技术栈建议

### MVP阶段
- **后端**: Python + FastAPI
- **数据库**: SQLite (简单) / PostgreSQL (生产)
- **向量存储**: Chroma (本地) / 可选跳过
- **LLM**: OpenAI API / Claude API
- **部署**: 本地运行

### 生产阶段
- **后端**: Python + FastAPI / Node.js + Express
- **数据库**: PostgreSQL
- **向量存储**: Pinecone / Weaviate
- **缓存**: Redis
- **部署**: Docker + Kubernetes

## 性能考虑

1. **Topic匹配优化**
   - 使用向量索引加速相似度计算
   - 缓存热门Topic
   - 限制返回Topic数量

2. **Message检索优化**
   - 分页加载
   - 摘要预生成
   - 增量更新

3. **存储优化**
   - Topic元数据单独存储
   - Message内容按需加载
   - 定期归档旧数据

## 下一步

查看 [MVP规划](../mvp/plan.md) 了解具体实施计划。
