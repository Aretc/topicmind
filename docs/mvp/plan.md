# TopicMind MVP 产品规划

## MVP目标
验证"话题管理+AI主动推荐"核心价值假设，在2-3周内完成可演示的原型。

## MVP范围

### 核心功能 (必须实现)

#### 1. 基础对话功能
- [ ] 用户可以与AI进行多轮对话
- [ ] 对话可以跨Session延续
- [ ] 支持查看历史消息

#### 2. 话题自动发现
- [ ] 消息数量达到阈值(20条)触发话题归类
- [ ] AI自动生成话题元数据(标题、简介、标签)
- [ ] 建立Message-Topic关联

#### 3. 话题主动推荐
- [ ] 新对话开始时自动匹配相关话题
- [ ] 向用户展示推荐话题列表
- [ ] 用户可以选择继续某个话题

#### 4. 基础存储
- [ ] Topic数据存储
- [ ] Message数据存储
- [ ] Session管理

### 可选功能 (时间允许)
- [ ] 消息多话题归属
- [ ] Sub-Agent深度检索
- [ ] Web UI美化
- [ ] 话题编辑功能

### 明确不做
- 向量存储和相似度检索
- 复杂的话题合并/归档
- 多用户支持
- 生产级部署

## 技术方案

### 技术栈
- **后端**: Python + FastAPI
- **数据库**: SQLite (简单快速)
- **LLM**: OpenAI API (gpt-4o-mini 降低成本)
- **前端**: 简单HTML + JavaScript (或Streamlit)

### 项目结构
```
ai-topic-memory/
├── src/
│   ├── __init__.py
│   ├── main.py              # FastAPI入口
│   ├── models.py            # 数据模型
│   ├── storage.py           # 存储层
│   ├── topic_manager.py     # 话题管理核心
│   ├── agents/
│   │   ├── __init__.py
│   │   ├── topic_generation.py   # Topic生成Agent
│   │   └── topic_retrieval.py    # Topic检索Agent
│   └── llm_client.py        # LLM客户端
├── static/                  # 前端文件
│   ├── index.html
│   └── app.js
├── data/                    # 数据存储
│   └── topicmind.db
├── requirements.txt
└── README.md
```

## 开发计划

### Week 1: 基础架构

#### Day 1-2: 项目搭建
- [ ] 创建项目结构
- [ ] 设置FastAPI基础框架
- [ ] 配置SQLite数据库
- [ ] 定义数据模型

#### Day 3-4: 核心存储层
- [ ] 实现Topic存储接口
- [ ] 实现Message存储接口
- [ ] 实现Session管理
- [ ] 编写基础测试

#### Day 5-7: 基础对话功能
- [ ] 实现对话API
- [ ] 创建简单前端界面
- [ ] 支持多轮对话
- [ ] 支持查看历史

### Week 2: 话题管理

#### Day 8-10: Topic生成Agent
- [ ] 实现话题发现触发逻辑
- [ ] 编写Topic生成Prompt
- [ ] 集成LLM生成元数据
- [ ] 测试话题生成质量

#### Day 11-12: Topic检索Agent
- [ ] 实现话题匹配算法
- [ ] 支持标题/简介/标签匹配
- [ ] 实现相似度排序
- [ ] 测试检索准确性

#### Day 13-14: 话题推荐功能
- [ ] 新对话时自动检索相关话题
- [ ] 前端展示推荐话题
- [ ] 用户选择话题后加载上下文
- [ ] 端到端测试

### Week 3: 完善与演示

#### Day 15-17: 功能完善
- [ ] 修复Bug
- [ ] 优化Prompt
- [ ] 添加错误处理
- [ ] 性能优化

#### Day 18-19: 演示准备
- [ ] 准备演示数据
- [ ] 编写使用文档
- [ ] 录制演示视频

#### Day 20-21: 总结与规划
- [ ] 收集反馈
- [ ] 总结经验
- [ ] 规划下一步

## 关键实现细节

### 1. Topic生成Prompt

```python
TOPIC_GENERATION_PROMPT = """
请分析以下对话，提取话题信息：

对话内容：
{conversation}

请生成以下信息（JSON格式）：
{{
    "title": "话题标题（10字以内，简洁明了）",
    "summary": "话题简介（50字以内，概括主要讨论内容）",
    "tags": ["标签1", "标签2", "标签3"]
}}

要求：
1. 标题要能准确概括对话的核心主题
2. 简介要包含讨论的主要内容和关键结论
3. 标签3-5个，涵盖技术领域、主题类型等维度
4. 如果对话涉及多个主题，选择最主要的一个

请直接返回JSON，不要包含其他内容。
"""
```

### 2. 话题匹配算法 (MVP简化版)

```python
def match_topics(query: str, topics: List[Topic]) -> List[TopicMatch]:
    """
    简化版话题匹配算法
    - 使用关键词匹配
    - 计算简单相似度分数
    """
    matches = []
    query_words = set(query.lower().split())
    
    for topic in topics:
        score = 0
        
        # 标题匹配 (权重: 0.5)
        title_words = set(topic.title.lower().split())
        title_overlap = len(query_words & title_words)
        score += 0.5 * (title_overlap / len(query_words))
        
        # 标签匹配 (权重: 0.3)
        tag_matches = sum(1 for tag in topic.tags if tag.lower() in query.lower())
        score += 0.3 * (tag_matches / len(topic.tags))
        
        # 简介匹配 (权重: 0.2)
        summary_words = set(topic.summary.lower().split())
        summary_overlap = len(query_words & summary_words)
        score += 0.2 * (summary_overlap / len(query_words))
        
        if score > 0.3:  # 阈值
            matches.append(TopicMatch(topic=topic, score=score))
    
    matches.sort(key=lambda x: x.score, reverse=True)
    return matches[:3]  # 返回前3个
```

### 3. 数据库Schema

```sql
-- Topics表
CREATE TABLE topics (
    id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    summary TEXT NOT NULL,
    tags TEXT NOT NULL,  -- JSON数组
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    last_accessed_at TIMESTAMP,
    relevance_score REAL DEFAULT 1.0
);

-- Messages表
CREATE TABLE messages (
    id TEXT PRIMARY KEY,
    session_id TEXT NOT NULL,
    role TEXT NOT NULL,  -- 'user' or 'assistant'
    content TEXT NOT NULL,
    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    topic_ids TEXT  -- JSON数组，可为空
);

-- Sessions表
CREATE TABLE sessions (
    id TEXT PRIMARY KEY,
    started_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    ended_at TIMESTAMP,
    topic_ids TEXT  -- JSON数组
);

-- Message-Topic关联表
CREATE TABLE message_topic (
    message_id TEXT,
    topic_id TEXT,
    PRIMARY KEY (message_id, topic_id),
    FOREIGN KEY (message_id) REFERENCES messages(id),
    FOREIGN KEY (topic_id) REFERENCES topics(id)
);
```

## 演示场景设计

### 场景1: 技术讨论
```
用户: 我想设计一个AI记忆系统
AI: 好的，我们可以讨论这个话题...

[进行20+轮对话，讨论架构、实现细节等]

[系统自动创建Topic]
标题: AI记忆系统设计
简介: 讨论了分层记忆架构、Sub-Agent设计、话题管理机制
标签: ["AI", "架构设计", "记忆系统"]

[用户关闭对话，第二天重新打开]

用户: 我们继续昨天那个项目
AI: 检测到相关话题: "AI记忆系统设计"
是否继续讨论这个话题?

用户: 是的
AI: 好的，上次我们讨论了分层记忆架构和Sub-Agent设计。
今天想深入哪个部分?
```

### 场景2: 多话题切换
```
用户: 讨论话题A...
[20条消息，创建Topic A]

用户: 换个话题，讨论话题B...
[20条消息，创建Topic B]

用户: 回到第一个话题
AI: 检测到多个相关话题:
1. Topic A (匹配度: 0.9)
2. Topic B (匹配度: 0.4)
您想继续哪个?
```

## 成功指标

### 功能指标
- [ ] 话题生成成功率 > 80%
- [ ] 话题推荐准确率 > 70%
- [ ] 系统响应时间 < 3秒

### 体验指标
- [ ] 用户能够理解话题概念
- [ ] 用户愿意使用话题推荐功能
- [ ] 跨Session对话体验流畅

## 风险与应对

| 风险 | 影响 | 应对措施 |
|------|------|----------|
| Topic生成质量差 | 高 | 优化Prompt，增加示例 |
| 话题匹配不准确 | 高 | 简化匹配逻辑，降低期望 |
| LLM API成本 | 中 | 使用gpt-4o-mini，限制调用频率 |
| 开发时间不足 | 中 | 严格按MVP范围，砍掉非核心功能 |

## 下一步规划

### MVP后可能的方向

#### 方向1: 开源项目
- 完善文档
- 发布到GitHub
- 建立社区

#### 方向2: 产品化
- 开发完整Web应用
- 支持多用户
- 提供托管服务

#### 方向3: 集成方案
- 开发LangChain集成
- 开发LlamaIndex集成
- 作为记忆层插件

## 资源需求

### 开发资源
- 开发者: 1-2人
- 时间: 2-3周
- LLM API费用: ~$50-100

### 技术资源
- OpenAI API Key
- Python开发环境
- 代码托管(GitHub)

---

**目标**: 2-3周内完成可演示的MVP，验证核心价值假设。

**关键成功因素**: 
1. 严格控制MVP范围
2. 快速迭代，及时验证
3. 关注核心体验，而非功能完善
