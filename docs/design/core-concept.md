# AI话题记忆系统 - 核心概念

## 项目代号
**TopicMind** (话题心智)

## 一句话描述
通过话题(Topic)组织AI对话历史，实现跨Session的连续对话体验，让AI能够主动回忆并继续之前的讨论。

## 核心问题
现有AI对话系统存在以下问题：
1. **Session边界限制** - 每次新对话都是"从零开始"
2. **记忆碎片化** - 重要讨论散落在不同会话中
3. **上下文恢复困难** - 用户需要重复说明背景
4. **缺乏主动性** - AI不会主动提醒之前的相关讨论

## 核心解决方案

### 三层记忆架构
```
┌─────────────────────────────────────────┐
│  Layer 3: 话题元数据层 (Topic Metadata)  │
│  ├── 标题: 快速识别话题主题               │
│  ├── 简介: 话题内容摘要                   │
│  └── 标签: 多维度分类、交叉检索           │
├─────────────────────────────────────────┤
│  Layer 2: 消息索引层 (Message Index)     │
│  ├── Message ID: 精确指向原始消息         │
│  └── 时间戳: 时序关系、对话流程重建       │
├─────────────────────────────────────────┤
│  Layer 1: 消息内容层 (Message Content)   │
│  └── 完整对话内容 (按需加载)              │
└─────────────────────────────────────────┘
```

### 关键创新点

#### 1. 话题解耦
- 消息不再绑定特定Session
- 一条消息可属于多个话题（多对多关系）
- 跨Session的话题延续

#### 2. 分层检索策略
- **浅层检索**: Topic元数据（标题、简介、标签）
- **深层检索**: Message内容（通过Sub-Agent按需获取）
- **优势**: 降低主Agent的Context占用

#### 3. AI主动推荐
- 新对话开始时，自动匹配相关Topic
- 主动询问用户:"是否继续讨论'XXX'话题?"
- 降低用户记忆负担

#### 4. Sub-Agent架构
- 记忆检索与主Agent分离
- 专门Agent负责Topic发现、Message检索
- 职责清晰，便于优化

## 核心数据模型

### Topic (话题)
```typescript
interface Topic {
  id: string;                    // 话题唯一ID
  title: string;                 // 话题标题
  summary: string;               // 话题简介
  tags: string[];                // 标签数组
  createdAt: timestamp;          // 创建时间
  updatedAt: timestamp;          // 最后更新时间
  messageIds: string[];          // 关联的消息ID列表
  messageCount: number;          // 消息数量
  lastAccessedAt: timestamp;     // 最后访问时间
  relevanceScore: number;        // 活跃度评分
}
```

### Message (消息)
```typescript
interface Message {
  id: string;                    // 消息唯一ID
  sessionId: string;             // 所属Session(用于追溯)
  role: 'user' | 'assistant';    // 角色
  content: string;               // 消息内容
  timestamp: timestamp;          // 时间戳
  topicIds: string[];            // 所属话题IDs (多对多)
  embedding?: number[];          // 向量嵌入(可选)
  metadata: {
    tokens: number;              // Token数
    importance?: number;         // 重要性评分
  };
}
```

### Session (会话)
```typescript
interface Session {
  id: string;
  startedAt: timestamp;
  endedAt?: timestamp;
  topicIds: string[];            // 本次Session涉及的话题
}
```

## 核心工作流程

### 1. 话题发现流程
```
消息累积 → 触发话题归类 → AI生成Topic元数据 → 建立Message-Topic关联
```

触发条件：
- 消息数量达到阈值(如20条)
- 检测到话题转变(内容变化度)
- 时间间隔超过阈值(如2小时)

### 2. 对话开始流程
```
用户输入 → Topic匹配 → 推荐相关话题 → 用户确认 → 加载历史上下文
```

### 3. 深度检索流程
```
需要深度信息 → 启动Sub-Agent → 检索相关Message → 总结关键信息 → 返回主Agent
```

## 与现有方案的核心差异

| 维度 | 现有方案(Mem0/Zep) | TopicMind |
|------|-------------------|-----------|
| 核心抽象 | 事实/实体 | 话题(Topic) |
| 组织方式 | 扁平化 | 分层(Topic-Message) |
| 检索粒度 | 细粒度(具体事实) | 粗到细(Topic→Message) |
| 用户交互 | 被动记忆 | 主动推荐 |
| 消息归属 | 一对一 | 多对多 |

## 适用场景

### 最佳场景
- 深度技术讨论
- 项目协作沟通
- 学习辅导对话
- 创意构思过程
- 任何需要跨会话延续的讨论

### 不太适合
- 一次性问答
- 简单任务执行
- 客服场景(已有成熟方案)

## 价值主张

1. **对用户**: 不再丢失讨论上下文，AI像老朋友一样记得你们的对话
2. **对开发者**: 提供一套开箱即用的话题管理基础设施
3. **对AI**: 降低Context占用，提升长期对话能力

## 下一步

查看 [架构设计](./architecture.md) 了解详细技术实现。
