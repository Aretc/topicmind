# TopicMind MVP 快速开始

## 项目概述

TopicMind是一个AI话题记忆系统，通过自动识别和组织对话话题，实现跨Session的连续对话体验。

## 核心功能

- ✅ **基础对话** - 与AI进行多轮对话
- ✅ **话题自动发现** - 消息达到20条自动触发话题归类
- ✅ **话题主动推荐** - 新对话开始时推荐相关历史话题
- ✅ **话题管理** - 查看和继续之前的话题
- ✅ **LM Studio集成** - 支持本地LLM，降低成本

## 启动步骤

### 1. 启动 LM Studio

1. 打开 LM Studio
2. 加载一个模型（建议使用 Qwen2.5-7B 或类似模型）
3. 开启 **Local Inference Server**
   - 端口: 1234 (默认)
   - 确保显示 "Server is running"

### 2. 启动 TopicMind

```bash
cd ai-topic-memory
python start.py
```

服务将启动在: http://localhost:8000

### 3. 打开浏览器访问

访问 http://localhost:8000 开始使用

## 使用流程

### 场景1: 创建新话题

1. 点击 "+ 新对话" 开始新会话
2. 与AI进行对话（约20条消息）
3. 系统自动创建话题，显示绿色通知
4. 在左侧可以看到新话题

### 场景2: 继续话题

1. 在左侧话题列表点击想要继续的话题
2. 系统自动加载该话题的历史消息
3. 继续讨论，新消息会自动归类到该话题

### 场景3: 话题推荐

1. 开始新对话
2. 输入与之前话题相关的内容
3. 系统检测到相关话题，显示推荐
4. 点击推荐话题即可继续

## API接口

### 聊天
```bash
POST /api/chat
{
    "message": "你好",
    "session_id": "可选",
    "continue_topic_id": "可选"
}
```

### 获取话题列表
```bash
GET /api/topics
```

### 获取话题详情
```bash
GET /api/topics/{topic_id}
```

### 创建新会话
```bash
POST /api/sessions
```

### 健康检查
```bash
GET /api/health
```

## 项目结构

```
ai-topic-memory/
├── src/
│   ├── main.py              # FastAPI主应用
│   ├── models.py            # 数据模型
│   ├── storage.py           # SQLite存储
│   ├── llm_client.py        # LM Studio客户端
│   ├── topic_manager.py     # 话题管理核心
│   └── agents/              # Sub-Agents
├── docs/                    # 文档
├── data/                    # 数据库文件
├── start.py                 # 启动脚本
└── requirements.txt         # 依赖
```

## 配置说明

### LM Studio 配置

默认连接到 `http://localhost:1234`，如需修改请编辑 `src/llm_client.py`：

```python
llm = LMStudioClient(base_url="http://localhost:1234/v1")
```

### 话题触发阈值

默认20条消息触发话题创建，可在 `src/topic_manager.py` 修改：

```python
self.topic_trigger_threshold = 20
```

## 注意事项

1. **必须先启动 LM Studio**，否则系统会显示 "未连接"
2. 话题创建需要一定时间（调用LLM生成元数据）
3. 数据存储在 `data/topicmind.db`，可随时删除重置
4. 建议使用较新的模型以获得更好的话题识别效果

## 故障排除

### 无法连接到 LM Studio
- 检查 LM Studio 是否已启动
- 检查 Local Inference Server 是否已开启
- 检查端口是否正确（默认1234）

### 话题创建失败
- 检查模型是否正确加载
- 查看控制台错误信息
- 可能是LLM返回格式不正确，多试几次

### 页面无法打开
- 检查服务是否已启动（端口8000）
- 检查是否有其他服务占用8000端口

## 下一步开发

- [ ] 消息多话题归属
- [ ] 话题合并/归档
- [ ] 向量检索集成
- [ ] 更智能的话题推荐
- [ ] 话题编辑功能

## 反馈

欢迎提出问题和建议！
