"""
TopicMind FastAPI 主应用
"""
import json
from datetime import datetime
from typing import List, Optional
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from .models import Message, Session
from .topic_manager import TopicManager
from .llm_client import get_llm_client

# 获取静态文件目录
STATIC_DIR = Path(__file__).parent / "static"


# 全局话题管理器
topic_manager: TopicManager = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期管理"""
    global topic_manager
    # 启动时初始化
    topic_manager = TopicManager()
    
    # 检查LM Studio连接
    llm = get_llm_client()
    if await llm.check_connection():
        print("✅ LM Studio 连接成功")
    else:
        print("⚠️  无法连接到 LM Studio，请确保 LM Studio 已启动并加载了模型")
        print("   默认地址: http://localhost:1234")
    
    yield
    
    # 关闭时清理
    if topic_manager:
        await topic_manager.close()


app = FastAPI(
    title="TopicMind",
    description="AI话题记忆系统",
    version="0.1.0",
    lifespan=lifespan
)

# 请求/响应模型
class ChatRequest(BaseModel):
    message: str
    session_id: Optional[str] = None
    continue_topic_id: Optional[str] = None


class ChatResponse(BaseModel):
    response: str
    session_id: str
    topic_created: Optional[dict] = None
    suggested_topics: Optional[List[dict]] = None


class TopicResponse(BaseModel):
    id: str
    title: str
    summary: str
    tags: List[str]
    message_count: int
    created_at: str


# 挂载静态文件
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

# API路由
@app.get("/")
async def root():
    """主页"""
    return FileResponse(
        str(STATIC_DIR / "index.html"),
        headers={
            "Cache-Control": "no-cache, no-store, must-revalidate",
            "Pragma": "no-cache",
            "Expires": "0"
        }
    )


@app.post("/api/chat", response_model=ChatResponse)
async def chat(request: ChatRequest):
    """
    聊天接口
    
    - 如果提供了 session_id，继续现有会话
    - 如果提供了 continue_topic_id，加载话题上下文
    - 如果没有提供 session_id，创建新会话
    """
    global topic_manager
    
    try:
        print(f"[Chat] 收到消息: {request.message[:50]}...")
        
        # 1. 处理会话
        if request.session_id:
            session = await topic_manager.get_session(request.session_id)
            if not session:
                raise HTTPException(status_code=404, detail="会话不存在")
            print(f"[Chat] 继续会话: {session.id}")
        else:
            session = await topic_manager.create_session()
            print(f"[Chat] 创建新会话: {session.id}")
        
        # 2. 准备上下文
        context_messages = []
        
        # 如果指定了话题，加载话题上下文
        if request.continue_topic_id:
            topic_context = await topic_manager.get_topic_context(
                request.continue_topic_id
            )
            if topic_context:
                context_messages = topic_context["messages"]
                print(f"[Chat] 加载话题上下文: {len(context_messages)} 条消息")
        
        # 3. 保存用户消息
        user_message = Message(
            session_id=session.id,
            role="user",
            content=request.message
        )
        
        # 4. 检查是否需要创建新话题
        print("[Chat] 处理用户消息...")
        topic = await topic_manager.process_new_message(user_message)
        if topic:
            print(f"[Chat] 创建新话题: {topic.title}")
        
        # 5. 调用LLM生成回复
        print("[Chat] 调用LLM生成回复...")
        llm = get_llm_client()
        
        # 构建消息列表
        messages = []
        
        # 添加系统提示
        messages.append({
            "role": "system",
            "content": "你是一个有帮助的AI助手。你会记住之前的对话内容，保持话题的连续性。"
        })
        
        # 添加上下文消息
        for msg in context_messages:
            messages.append({
                "role": msg.role,
                "content": msg.content
            })
        
        # 添加当前消息
        messages.append({
            "role": "user",
            "content": request.message
        })
        
        # 调用LLM
        llm_response = await llm.chat_completion(messages)
        print("[Chat] LLM响应完成")
        
        if "choices" in llm_response and len(llm_response["choices"]) > 0:
            ai_content = llm_response["choices"][0]["message"]["content"]
        else:
            ai_content = "抱歉，我无法生成回复。"
        
        # 6. 保存AI回复
        ai_message = Message(
            session_id=session.id,
            role="assistant",
            content=ai_content
        )
        await topic_manager.process_new_message(ai_message, check_topic_creation=False)
        
        # 7. 查找相关话题（用于推荐）
        suggested_topics = await topic_manager.find_related_topics(
            request.message,
            top_k=3
        )
        
        # 8. 构建响应
        response = ChatResponse(
            response=ai_content,
            session_id=session.id,
            topic_created={
                "id": topic.id,
                "title": topic.title
            } if topic else None,
            suggested_topics=[
                {
                    "id": match.topic.id,
                    "title": match.topic.title,
                    "score": match.score,
                    "summary": match.topic.summary
                }
                for match in suggested_topics
            ] if suggested_topics else None
        )
        
        return response
        
    except Exception as e:
        print(f"聊天处理错误: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/topics", response_model=List[TopicResponse])
async def get_topics():
    """获取所有话题"""
    global topic_manager
    topics = await topic_manager.get_all_topics()
    
    return [
        TopicResponse(
            id=topic.id,
            title=topic.title,
            summary=topic.summary,
            tags=topic.tags,
            message_count=topic.message_count,
            created_at=topic.created_at.isoformat()
        )
        for topic in topics
    ]


@app.get("/api/topics/{topic_id}")
async def get_topic(topic_id: str):
    """获取话题详情"""
    global topic_manager
    
    context = await topic_manager.get_topic_context(topic_id)
    if not context:
        raise HTTPException(status_code=404, detail="话题不存在")
    
    return {
        "topic": {
            "id": context["topic"].id,
            "title": context["topic"].title,
            "summary": context["topic"].summary,
            "tags": context["topic"].tags,
            "message_count": context["topic"].message_count,
            "created_at": context["topic"].created_at.isoformat()
        },
        "messages": [
            {
                "id": msg.id,
                "role": msg.role,
                "content": msg.content,
                "timestamp": msg.timestamp.isoformat()
            }
            for msg in context["messages"]
        ]
    }


@app.post("/api/sessions")
async def create_session():
    """创建新会话"""
    global topic_manager
    session = await topic_manager.create_session()
    return {
        "session_id": session.id,
        "started_at": session.started_at.isoformat()
    }


def get_simple_test_interface() -> str:
    """获取简单测试界面"""
    return """<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>简单测试</title>
    <style>
        body { font-family: Arial, sans-serif; padding: 20px; max-width: 800px; margin: 0 auto; }
        #messages { border: 1px solid #ccc; height: 400px; overflow-y: auto; padding: 10px; margin-bottom: 10px; background: #fafafa; }
        .message { margin: 10px 0; padding: 10px; background: #f0f0f0; border-radius: 5px; }
        .message.user { background: #007bff; color: white; }
        .message.assistant { background: #e3f2fd; }
        input { width: 70%; padding: 10px; font-size: 14px; }
        button { padding: 10px 20px; font-size: 14px; cursor: pointer; }
        .status { margin-bottom: 10px; padding: 10px; background: #f0f0f0; border-radius: 5px; }
    </style>
</head>
<body>
    <h1>TopicMind 简单测试</h1>
    <div class="status" id="status">状态: 检查中...</div>
    <div id="messages"></div>
    <input type="text" id="input" placeholder="输入消息...">
    <button onclick="send()">发送</button>
    <button onclick="newChat()">新对话</button>

    <script>
        var messages = document.getElementById('messages');
        var input = document.getElementById('input');
        var statusDiv = document.getElementById('status');
        var sessionId = null;
        var isWaiting = false;

        // 检查健康状态
        function checkHealth() {
            fetch('/api/health')
                .then(function(response) { return response.json(); })
                .then(function(data) {
                    if (data.lm_studio_connected) {
                        statusDiv.textContent = '状态: 已连接 (LM Studio运行正常)';
                        statusDiv.style.background = '#d4edda';
                    } else {
                        statusDiv.textContent = '状态: LM Studio未连接';
                        statusDiv.style.background = '#f8d7da';
                    }
                })
                .catch(function() {
                    statusDiv.textContent = '状态: 服务器连接失败';
                    statusDiv.style.background = '#f8d7da';
                });
        }

        // 创建新会话
        function newChat() {
            fetch('/api/sessions', { method: 'POST' })
                .then(function(response) { return response.json(); })
                .then(function(data) {
                    sessionId = data.session_id;
                    messages.innerHTML = '';
                    addMessage('system', '新对话已开始，会话ID: ' + sessionId);
                })
                .catch(function(error) {
                    addMessage('system', '创建会话失败: ' + error);
                });
        }

        // 添加消息
        function addMessage(role, content) {
            var div = document.createElement('div');
            div.className = 'message ' + role;
            div.textContent = (role === 'user' ? '你' : role === 'assistant' ? 'AI' : '系统') + ': ' + content;
            messages.appendChild(div);
            messages.scrollTop = messages.scrollHeight;
        }

        // 发送消息
        function send() {
            if (isWaiting) return;
            
            var text = input.value.trim();
            if (!text) return;
            
            if (!sessionId) {
                alert('请先点击"新对话"创建会话');
                return;
            }
            
            addMessage('user', text);
            input.value = '';
            isWaiting = true;
            
            fetch('/api/chat', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    message: text,
                    session_id: sessionId
                })
            })
            .then(function(response) { return response.json(); })
            .then(function(data) {
                addMessage('assistant', data.response);
                sessionId = data.session_id;
                
                if (data.topic_created) {
                    addMessage('system', '已创建新话题: ' + data.topic_created.title);
                }
                
                isWaiting = false;
            })
            .catch(function(error) {
                addMessage('system', '发送失败: ' + error);
                isWaiting = false;
            });
        }

        // 回车发送
        input.addEventListener('keypress', function(e) {
            if (e.key === 'Enter') send();
        });

        // 初始化
        checkHealth();
        newChat();
        setInterval(checkHealth, 30000);
    </script>
</body>
</html>"""


@app.get("/api/health")
async def health_check():
    """健康检查"""
    llm = get_llm_client()
    lm_studio_connected = await llm.check_connection()
    
    return {
        "status": "healthy",
        "lm_studio_connected": lm_studio_connected,
        "timestamp": datetime.now().isoformat()
    }


def get_html_interface() -> str:
    """获取HTML界面"""
    return """
<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <meta http-equiv="Cache-Control" content="no-cache, no-store, must-revalidate">
    <meta http-equiv="Pragma" content="no-cache">
    <meta http-equiv="Expires" content="0">
    <title>TopicMind - AI话题记忆系统</title>
    <style>
        * {
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }
        
        body {
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
            background: #f5f5f5;
            height: 100vh;
            display: flex;
        }
        
        .sidebar {
            width: 300px;
            background: white;
            border-right: 1px solid #e0e0e0;
            display: flex;
            flex-direction: column;
        }
        
        .sidebar-header {
            padding: 20px;
            border-bottom: 1px solid #e0e0e0;
        }
        
        .sidebar-header h1 {
            font-size: 20px;
            color: #333;
            margin-bottom: 5px;
        }
        
        .sidebar-header p {
            font-size: 12px;
            color: #666;
        }
        
        .new-chat-btn {
            margin: 15px 20px;
            padding: 10px;
            background: #007bff;
            color: white;
            border: none;
            border-radius: 6px;
            cursor: pointer;
            font-size: 14px;
        }
        
        .new-chat-btn:hover {
            background: #0056b3;
        }
        
        .topics-list {
            flex: 1;
            overflow-y: auto;
            padding: 10px;
        }
        
        .topic-item {
            padding: 12px;
            margin-bottom: 8px;
            background: #f8f9fa;
            border-radius: 6px;
            cursor: pointer;
            transition: background 0.2s;
        }
        
        .topic-item:hover {
            background: #e9ecef;
        }
        
        .topic-item.active {
            background: #007bff;
            color: white;
        }
        
        .topic-title {
            font-weight: 500;
            margin-bottom: 4px;
        }
        
        .topic-summary {
            font-size: 12px;
            color: #666;
            overflow: hidden;
            text-overflow: ellipsis;
            white-space: nowrap;
        }
        
        .topic-item.active .topic-summary {
            color: #e0e0e0;
        }
        
        .main-content {
            flex: 1;
            display: flex;
            flex-direction: column;
        }
        
        .chat-header {
            padding: 15px 20px;
            background: white;
            border-bottom: 1px solid #e0e0e0;
            display: flex;
            justify-content: space-between;
            align-items: center;
        }
        
        .chat-header h2 {
            font-size: 16px;
            color: #333;
        }
        
        .connection-status {
            font-size: 12px;
            padding: 4px 8px;
            border-radius: 4px;
        }
        
        .connection-status.connected {
            background: #d4edda;
            color: #155724;
        }
        
        .connection-status.disconnected {
            background: #f8d7da;
            color: #721c24;
        }
        
        .chat-messages {
            flex: 1;
            overflow-y: auto;
            padding: 20px;
        }
        
        .message {
            margin-bottom: 15px;
            display: flex;
            flex-direction: column;
        }
        
        .message.user {
            align-items: flex-end;
        }
        
        .message.assistant {
            align-items: flex-start;
        }
        
        .message-content {
            max-width: 70%;
            padding: 12px 16px;
            border-radius: 12px;
            word-wrap: break-word;
            line-height: 1.6;
        }
        
        /* Markdown样式 */
        .message-content h1,
        .message-content h2,
        .message-content h3,
        .message-content h4 {
            margin-top: 16px;
            margin-bottom: 8px;
            font-weight: 600;
        }
        
        .message-content h1 { font-size: 1.5em; }
        .message-content h2 { font-size: 1.3em; }
        .message-content h3 { font-size: 1.1em; }
        .message-content h4 { font-size: 1em; }
        
        .message-content p {
            margin-bottom: 12px;
        }
        
        .message-content p:last-child {
            margin-bottom: 0;
        }
        
        .message-content ul,
        .message-content ol {
            margin-bottom: 12px;
            padding-left: 24px;
        }
        
        .message-content li {
            margin-bottom: 4px;
        }
        
        .message-content code {
            background: rgba(0, 0, 0, 0.05);
            padding: 2px 6px;
            border-radius: 3px;
            font-family: 'Monaco', 'Menlo', 'Ubuntu Mono', monospace;
            font-size: 0.9em;
        }
        
        .message-content pre {
            background: #f5f5f5;
            padding: 12px;
            border-radius: 6px;
            overflow-x: auto;
            margin-bottom: 12px;
        }
        
        .message-content pre code {
            background: none;
            padding: 0;
        }
        
        .message-content blockquote {
            border-left: 4px solid #ddd;
            padding-left: 12px;
            margin-left: 0;
            margin-bottom: 12px;
            color: #666;
        }
        
        .message-content table {
            border-collapse: collapse;
            width: 100%;
            margin-bottom: 12px;
        }
        
        .message-content th,
        .message-content td {
            border: 1px solid #ddd;
            padding: 8px;
            text-align: left;
        }
        
        .message-content th {
            background: #f5f5f5;
            font-weight: 600;
        }
        
        .message-content hr {
            border: none;
            border-top: 1px solid #ddd;
            margin: 16px 0;
        }
        
        .message-content a {
            color: #007bff;
            text-decoration: none;
        }
        
        .message-content a:hover {
            text-decoration: underline;
        }
        
        /* AI消息的Markdown样式调整 */
        .message.assistant .message-content {
            background: white;
            color: #333;
            border: 1px solid #e0e0e0;
        }
        
        .message.assistant .message-content code {
            background: #f5f5f5;
        }
        
        .message.assistant .message-content blockquote {
            border-left-color: #007bff;
        }
        
        .message.user .message-content {
            background: #007bff;
            color: white;
        }
        
        .message.assistant .message-content {
            background: white;
            color: #333;
            border: 1px solid #e0e0e0;
        }
        
        .message-role {
            font-size: 11px;
            color: #666;
            margin-bottom: 4px;
        }
        
        .suggested-topics {
            background: #fff3cd;
            border: 1px solid #ffeaa7;
            border-radius: 8px;
            padding: 12px;
            margin: 10px 20px;
        }
        
        .suggested-topics h4 {
            font-size: 13px;
            color: #856404;
            margin-bottom: 8px;
        }
        
        .suggested-topic-item {
            padding: 8px 12px;
            margin-bottom: 6px;
            background: white;
            border-radius: 4px;
            cursor: pointer;
            font-size: 13px;
        }
        
        .suggested-topic-item:hover {
            background: #f8f9fa;
        }
        
        .chat-input-container {
            padding: 20px;
            background: white;
            border-top: 1px solid #e0e0e0;
        }
        
        .chat-input-wrapper {
            display: flex;
            gap: 10px;
        }
        
        .chat-input {
            flex: 1;
            padding: 12px;
            border: 1px solid #e0e0e0;
            border-radius: 6px;
            font-size: 14px;
            resize: none;
        }
        
        .chat-input:focus {
            outline: none;
            border-color: #007bff;
        }
        
        .send-btn {
            padding: 12px 24px;
            background: #007bff;
            color: white;
            border: none;
            border-radius: 6px;
            cursor: pointer;
            font-size: 14px;
        }
        
        .send-btn:hover {
            background: #0056b3;
        }
        
        .send-btn:disabled {
            background: #ccc;
            cursor: not-allowed;
        }
        
        .loading {
            display: none;
            text-align: center;
            padding: 20px;
            color: #666;
        }
        
        .loading.show {
            display: block;
        }
        
        .topic-created-notice {
            background: #d4edda;
            border: 1px solid #c3e6cb;
            color: #155724;
            padding: 10px 15px;
            border-radius: 6px;
            margin: 10px 20px;
            font-size: 13px;
        }
    </style>
</head>
<body>
    <div class="sidebar">
        <div class="sidebar-header">
            <h1>TopicMind</h1>
            <p>AI话题记忆系统</p>
        </div>
        <button class="new-chat-btn" onclick="startNewChat()">+ 新对话</button>
        <div class="topics-list" id="topicsList">
            <!-- 话题列表将在这里动态生成 -->
        </div>
    </div>
    
    <div class="main-content">
        <div class="chat-header">
            <h2 id="chatTitle">新对话</h2>
            <span class="connection-status disconnected" id="connectionStatus">未连接</span>
        </div>
        
        <div class="chat-messages" id="chatMessages">
            <!-- 消息将在这里动态生成 -->
        </div>
        
        <div class="loading" id="loading">
            正在思考...
        </div>
        
        <div class="suggested-topics" id="suggestedTopics" style="display: none;">
            <h4>💡 检测到相关话题，是否继续讨论？</h4>
            <div id="suggestedTopicsList"></div>
        </div>
        
        <div class="topic-created-notice" id="topicCreatedNotice" style="display: none;">
        </div>
        
        <div class="chat-input-container">
            <div class="chat-input-wrapper">
                <textarea class="chat-input" id="chatInput" rows="2" placeholder="输入消息..."></textarea>
                <button class="send-btn" id="sendBtn" onclick="sendMessage()">发送</button>
            </div>
        </div>
    </div>

    <!-- Markdown渲染库 -->
    <script src="https://cdn.jsdelivr.net/npm/marked/marked.min.js"></script>
    <script>
        let currentSessionId = null;
        let currentTopicId = null;
        let isWaiting = false;
        
        // 配置marked选项
        marked.setOptions({
            breaks: true,  // 支持换行
            gfm: true,     // GitHub风格Markdown
            headerIds: false,  // 不生成header id
            mangle: false  // 不转义header
        });

        // 初始化
        document.addEventListener('DOMContentLoaded', async () => {
            await checkHealth();
            await loadTopics();
            await startNewChat();
            
            // 定期检查连接状态
            setInterval(checkHealth, 30000);
            
            // 绑定回车发送事件
            const chatInput = document.getElementById('chatInput');
            if (chatInput) {
                chatInput.addEventListener('keypress', (e) => {
                    if (e.key === 'Enter' && !e.shiftKey) {
                        e.preventDefault();
                        sendMessage();
                    }
                });
            }
        });

        // 检查健康状态
        async function checkHealth() {
            try {
                const response = await fetch('/api/health');
                const data = await response.json();
                
                const statusEl = document.getElementById('connectionStatus');
                if (data.lm_studio_connected) {
                    statusEl.textContent = '已连接';
                    statusEl.className = 'connection-status connected';
                } else {
                    statusEl.textContent = '未连接';
                    statusEl.className = 'connection-status disconnected';
                }
            } catch (error) {
                console.error('健康检查失败:', error);
            }
        }

        // 加载话题列表
        async function loadTopics() {
            try {
                const response = await fetch('/api/topics');
                const topics = await response.json();
                
                const topicsList = document.getElementById('topicsList');
                topicsList.innerHTML = '';
                
                topics.forEach(topic => {
                    const topicEl = document.createElement('div');
                    topicEl.className = 'topic-item';
                    topicEl.onclick = () => continueTopic(topic.id, topic.title);
                    topicEl.innerHTML = `
                        <div class="topic-title">${topic.title}</div>
                        <div class="topic-summary">${topic.summary}</div>
                    `;
                    topicsList.appendChild(topicEl);
                });
            } catch (error) {
                console.error('加载话题失败:', error);
            }
        }

        // 开始新对话
        async function startNewChat() {
            try {
                const response = await fetch('/api/sessions', {
                    method: 'POST'
                });
                const data = await response.json();
                
                currentSessionId = data.session_id;
                currentTopicId = null;
                
                document.getElementById('chatTitle').textContent = '新对话';
                document.getElementById('chatMessages').innerHTML = '';
                document.getElementById('suggestedTopics').style.display = 'none';
                document.getElementById('topicCreatedNotice').style.display = 'none';
                
                // 移除所有active类
                document.querySelectorAll('.topic-item').forEach(el => {
                    el.classList.remove('active');
                });
            } catch (error) {
                console.error('创建会话失败:', error);
                alert('创建会话失败，请刷新页面重试');
            }
        }

        // 继续话题
        async function continueTopic(topicId, topicTitle) {
            currentTopicId = topicId;
            document.getElementById('chatTitle').textContent = '话题: ' + topicTitle;
            document.getElementById('suggestedTopics').style.display = 'none';
            
            // 加载话题历史
            try {
                const response = await fetch('/api/topics/' + topicId);
                const data = await response.json();
                
                const messagesContainer = document.getElementById('chatMessages');
                messagesContainer.innerHTML = '';
                
                data.messages.forEach(msg => {
                    addMessage(msg.role, msg.content);
                });
                
                // 更新active状态
                document.querySelectorAll('.topic-item').forEach(el => {
                    el.classList.remove('active');
                });
                event.currentTarget.classList.add('active');
            } catch (error) {
                console.error('加载话题失败:', error);
            }
        }

        // HTML转义函数
        function escapeHtml(text) {
            const div = document.createElement('div');
            div.textContent = text;
            return div.innerHTML;
        }
        
        // 添加消息到界面
        function addMessage(role, content) {
            try {
                const messagesContainer = document.getElementById('chatMessages');
                const messageEl = document.createElement('div');
                messageEl.className = 'message ' + role;
                
                // 使用marked渲染Markdown
                var renderedContent;
                if (role === 'user') {
                    // 用户消息：简单转义HTML，保留换行
                    var escaped = escapeHtml(content);
                    renderedContent = escaped.split('\n').join('<br>');
                } else {
                    // AI消息：渲染Markdown
                    renderedContent = marked.parse(content);
                }
                
                var roleText = role === 'user' ? '你' : 'AI';
                messageEl.innerHTML = '<div class="message-role">' + roleText + '</div>' +
                    '<div class="message-content">' + renderedContent + '</div>';
                messagesContainer.appendChild(messageEl);
                messagesContainer.scrollTop = messagesContainer.scrollHeight;
            } catch (e) {
                console.error('addMessage error:', e);
            }
        }

        // 发送消息
        async function sendMessage() {
            if (isWaiting) return;
            
            const input = document.getElementById('chatInput');
            const message = input.value.trim();
            
            if (!message) return;
            
            // 清空输入
            input.value = '';
            
            // 添加用户消息到界面
            addMessage('user', message);
            
            // 显示加载状态
            isWaiting = true;
            document.getElementById('loading').classList.add('show');
            document.getElementById('sendBtn').disabled = true;
            
            try {
                const response = await fetch('/api/chat', {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/json'
                    },
                    body: JSON.stringify({
                        message: message,
                        session_id: currentSessionId,
                        continue_topic_id: currentTopicId
                    })
                });
                
                const data = await response.json();
                
                // 添加AI回复
                addMessage('assistant', data.response);
                
                // 更新会话ID
                currentSessionId = data.session_id;
                
                // 显示话题创建通知
                if (data.topic_created) {
                    const notice = document.getElementById('topicCreatedNotice');
                    notice.textContent = '✅ 已创建新话题: ' + data.topic_created.title;
                    notice.style.display = 'block';
                    
                    // 刷新话题列表
                    await loadTopics();
                    
                    // 3秒后隐藏通知
                    setTimeout(function() {
                        notice.style.display = 'none';
                    }, 3000);
                }
                
                // 显示推荐话题
                if (data.suggested_topics && data.suggested_topics.length > 0 && !currentTopicId) {
                    const suggestedContainer = document.getElementById('suggestedTopics');
                    const suggestedList = document.getElementById('suggestedTopicsList');
                    
                    suggestedList.innerHTML = '';
                    data.suggested_topics.forEach(function(topic) {
                        const topicEl = document.createElement('div');
                        topicEl.className = 'suggested-topic-item';
                        var scorePercent = Math.round(topic.score * 100);
                        topicEl.textContent = topic.title + ' (匹配度: ' + scorePercent + '%)';
                        topicEl.onclick = function() {
                            currentTopicId = topic.id;
                            document.getElementById('chatTitle').textContent = '话题: ' + topic.title;
                            suggestedContainer.style.display = 'none';
                            addMessage('system', '继续讨论话题: ' + topic.title);
                        };
                        suggestedList.appendChild(topicEl);
                    });
                    
                    suggestedContainer.style.display = 'block';
                }
                
            } catch (error) {
                console.error('发送消息失败:', error);
                addMessage('assistant', '抱歉，发生了错误，请重试。');
            } finally {
                isWaiting = false;
                document.getElementById('loading').classList.remove('show');
                document.getElementById('sendBtn').disabled = false;
            }
        }

    </script>
</body>
</html>
    """


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
