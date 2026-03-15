# TopicMind - AI话题记忆系统

> 通过话题(Topic)组织AI对话历史，实现跨Session的连续对话体验

## 项目简介

TopicMind是一个创新的AI记忆管理系统，它通过自动识别和组织对话话题，让AI能够：

- 🧠 **记住你们的讨论** - 跨Session保持话题连续性
- 🔍 **主动回忆话题** - 开始对话时推荐相关历史话题
- 📚 **智能组织信息** - 自动归类消息到话题，支持多话题归属
- ⚡ **高效检索** - 分层检索策略，降低Context占用

## 核心特性

### 1. 三层记忆架构
```
Topic元数据层 (标题/简介/标签)
    ↓
Message索引层 (ID/时间戳)
    ↓
Message内容层 (按需加载)
```

### 2. AI主动推荐
```
用户: "我们继续昨天那个项目"
AI: "检测到相关话题: 'AI记忆系统设计'，是否继续讨论?"
```

### 3. 话题自动发现
- 消息达到阈值自动触发话题归类
- AI自动生成话题标题、简介、标签
- 支持消息多话题归属

### 4. Sub-Agent架构
- 记忆检索与主Agent分离
- 专门Agent负责Topic发现、Message检索
- 降低主Agent Context占用

## 项目结构

```
ai-topic-memory/
├── docs/                    # 文档
│   ├── design/             # 设计文档
│   │   ├── core-concept.md # 核心概念
│   │   └── architecture.md # 架构设计
│   ├── research/           # 调研文档
│   │   └── market-analysis.md # 市场分析
│   └── mvp/                # MVP规划
│       └── plan.md         # 开发计划
├── src/                    # 源代码 (MVP开发中)
└── README.md              # 本文件
```

## 快速开始

### 环境要求
- Python 3.9+
- OpenAI API Key

### 安装 (即将推出)

```bash
# 克隆仓库
git clone https://github.com/yourusername/topicmind.git
cd topicmind

# 安装依赖
pip install -r requirements.txt

# 配置环境变量
export OPENAI_API_KEY="your-api-key"

# 启动服务
python src/main.py
```

### 使用示例

```python
from topicmind import TopicManager

# 初始化话题管理器
topic_manager = TopicManager()

# 处理新消息
topic = await topic_manager.process_new_message({
    "role": "user",
    "content": "我想设计一个AI记忆系统"
})

# 查找相关话题
related_topics = await topic_manager.find_related_topics(
    "AI记忆项目",
    top_k=3
)
```

## 与现有方案对比

| 特性 | Mem0 | Zep | TopicMind |
|------|------|-----|-----------|
| 核心抽象 | 事实/实体 | 知识图谱 | **话题(Topic)** |
| 自动归类 | ✅ | ✅ | ✅ |
| 跨Session | ✅ | ✅ | ✅ |
| 主动推荐 | ❌ | ❌ | **✅** |
| 消息多归属 | ❌ | ❌ | **✅** |
| 分层检索 | ✅ | ✅ | **✅** |

## 适用场景

- 💻 **深度技术讨论** - 复杂项目的技术方案探讨
- 📖 **学习辅导** - 持续的学习对话，追踪知识点
- 🎨 **创意构思** - 创意项目的持续迭代
- 🤝 **项目协作** - 团队协作中的话题追踪

## 技术架构

```
用户交互层 (Web UI / CLI / API)
    ↓
主Agent层 (对话处理 / 上下文管理)
    ↓
Sub-Agent层
├── Topic检索Agent
├── Topic生成Agent
└── Message检索Agent
    ↓
数据存储层
├── Topic Store
├── Message Store
└── Vector Store (可选)
```

## 开发路线图

### Phase 1: MVP (2-3周)
- [ ] 基础对话功能
- [ ] 话题自动发现
- [ ] 话题主动推荐
- [ ] 简单Web界面

### Phase 2: 增强 (4-6周)
- [ ] 消息多话题归属
- [ ] Sub-Agent深度检索
- [ ] 话题合并/归档
- [ ] 向量检索集成

### Phase 3: 生态 (持续)
- [ ] LangChain集成
- [ ] LlamaIndex集成
- [ ] 开源社区建设

## 文档

- [核心概念](./docs/design/core-concept.md) - 了解TopicMind的设计理念
- [架构设计](./docs/design/architecture.md) - 深入技术实现细节
- [市场分析](./docs/research/market-analysis.md) - 竞品分析和市场机会
- [MVP规划](./docs/mvp/plan.md) - 开发计划和实施细节

## 贡献

我们欢迎所有形式的贡献！

- 🐛 提交Bug报告
- 💡 提出新功能建议
- 🔧 提交Pull Request
- 📖 改进文档

## 许可证

MIT License - 详见 [LICENSE](./LICENSE) 文件

## 联系方式

- 📧 Email: your-email@example.com
- 💬 Discord: [加入讨论](https://discord.gg/your-server)
- 🐦 Twitter: [@TopicMind](https://twitter.com/topicmind)

## 致谢

感谢以下项目和研究为本项目提供的启发：

- [Mem0](https://github.com/mem0ai/mem0) - 智能记忆层
- [Zep](https://github.com/getzep/zep) - 时序知识图谱记忆
- [LangChain](https://github.com/langchain-ai/langchain) - LLM应用框架

---

**TopicMind** - 让AI像老朋友一样记住你们的对话 🧠💬
