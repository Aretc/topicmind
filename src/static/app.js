// TopicMind Frontend Application
// 使用传统ES5语法确保最大兼容性

var currentSessionId = null;
var currentTopicId = null;
var isWaiting = false;

// DOM元素缓存
var chatMessages, chatInput, sendBtn, chatTitle, connectionStatus;
var topicsList, loading, suggestedTopics, suggestedTopicsList, topicCreatedNotice;

// 初始化
document.addEventListener('DOMContentLoaded', function() {
    console.log('App initializing...');
    
    // 缓存DOM元素
    chatMessages = document.getElementById('chatMessages');
    chatInput = document.getElementById('chatInput');
    sendBtn = document.getElementById('sendBtn');
    chatTitle = document.getElementById('chatTitle');
    connectionStatus = document.getElementById('connectionStatus');
    topicsList = document.getElementById('topicsList');
    loading = document.getElementById('loading');
    suggestedTopics = document.getElementById('suggestedTopics');
    suggestedTopicsList = document.getElementById('suggestedTopicsList');
    topicCreatedNotice = document.getElementById('topicCreatedNotice');
    
    console.log('Elements cached:', {
        chatMessages: !!chatMessages,
        chatInput: !!chatInput,
        sendBtn: !!sendBtn
    });
    
    // 绑定事件
    if (chatInput) {
        chatInput.addEventListener('keypress', function(e) {
            if (e.key === 'Enter' && !e.shiftKey) {
                e.preventDefault();
                window.sendMessage();
            }
        });
    }
    
    // 初始化
    checkHealth();
    loadTopics();
    startNewChat();
    
    // 定期检查
    setInterval(checkHealth, 30000);
    
    console.log('App initialized');
});

// 检查健康状态
function checkHealth() {
    fetch('/api/health')
        .then(function(response) { return response.json(); })
        .then(function(data) {
            if (data.lm_studio_connected) {
                connectionStatus.textContent = '已连接';
                connectionStatus.className = 'connection-status connected';
            } else {
                connectionStatus.textContent = '未连接';
                connectionStatus.className = 'connection-status disconnected';
            }
        })
        .catch(function() {
            connectionStatus.textContent = '未连接';
            connectionStatus.className = 'connection-status disconnected';
        });
}

// 加载话题列表
function loadTopics() {
    fetch('/api/topics')
        .then(function(response) { return response.json(); })
        .then(function(topics) {
            renderTopics(topics);
        })
        .catch(function(error) {
            console.error('Failed to load topics:', error);
        });
}

function renderTopics(topics) {
    if (!topicsList) return;
    
    topicsList.innerHTML = '';
    
    if (topics.length === 0) {
        topicsList.innerHTML = '<div style="padding: 20px; text-align: center; color: #999;">暂无话题</div>';
        return;
    }

    topics.forEach(function(topic) {
        var topicEl = document.createElement('div');
        topicEl.className = 'topic-item';
        topicEl.onclick = function() { window.continueTopic(topic.id, topic.title); };
        
        var html = '<div class="topic-title">' + escapeHtml(topic.title) + '</div>' +
                  '<div class="topic-summary">' + escapeHtml(topic.summary) + '</div>';
        
        if (topic.tags && topic.tags.length > 0) {
            html += '<div class="topic-tags">';
            topic.tags.slice(0, 3).forEach(function(tag) {
                html += '<span class="topic-tag">' + escapeHtml(tag) + '</span>';
            });
            html += '</div>';
        }
        
        topicEl.innerHTML = html;
        topicsList.appendChild(topicEl);
    });
}

// 开始新对话
function startNewChat() {
    console.log('Starting new chat...');
    
    fetch('/api/sessions', { method: 'POST' })
        .then(function(response) { return response.json(); })
        .then(function(data) {
            console.log('Session created:', data.session_id);
            currentSessionId = data.session_id;
            currentTopicId = null;
            
            if (chatTitle) chatTitle.textContent = '新对话';
            if (chatMessages) {
                chatMessages.innerHTML = 
                    '<div class="empty-state">' +
                        '<div class="empty-state-icon">💬</div>' +
                        '<h3>开始新的对话</h3>' +
                        '<p>输入消息开始与AI助手交流</p>' +
                    '</div>';
            }
            if (suggestedTopics) suggestedTopics.style.display = 'none';
            if (topicCreatedNotice) topicCreatedNotice.style.display = 'none';
            
            // 移除active类
            document.querySelectorAll('.topic-item').forEach(function(el) {
                el.classList.remove('active');
            });
        })
        .catch(function(error) {
            console.error('Failed to create session:', error);
            alert('创建会话失败，请刷新页面重试');
        });
}

// 继续话题
function continueTopic(topicId, topicTitle) {
    console.log('Continuing topic:', topicId, topicTitle);
    
    currentTopicId = topicId;
    if (chatTitle) chatTitle.textContent = '话题: ' + topicTitle;
    if (suggestedTopics) suggestedTopics.style.display = 'none';
    
    fetch('/api/topics/' + topicId)
        .then(function(response) { return response.json(); })
        .then(function(data) {
            if (chatMessages) {
                chatMessages.innerHTML = '';
                
                if (data.messages && data.messages.length > 0) {
                    data.messages.forEach(function(msg) {
                        addMessage(msg.role, msg.content);
                    });
                }
            }
            
            // 更新active状态
            document.querySelectorAll('.topic-item').forEach(function(el) {
                el.classList.remove('active');
            });
            if (event && event.currentTarget) {
                event.currentTarget.classList.add('active');
            }
        })
        .catch(function(error) {
            console.error('Failed to load topic:', error);
        });
}

// 发送消息
function sendMessage() {
    console.log('sendMessage called, isWaiting:', isWaiting);
    
    if (isWaiting) {
        console.log('Already waiting, returning');
        return;
    }
    
    if (!chatInput) {
        console.error('chatInput not found');
        return;
    }
    
    var message = chatInput.value.trim();
    console.log('Message content:', message);
    
    if (!message) {
        console.log('Empty message, returning');
        return;
    }
    
    // 清除空状态
    if (chatMessages && chatMessages.querySelector('.empty-state')) {
        chatMessages.innerHTML = '';
    }
    
    // 添加用户消息
    addMessage('user', message);
    chatInput.value = '';
    
    // 显示加载状态
    isWaiting = true;
    if (loading) loading.classList.add('show');
    if (sendBtn) sendBtn.disabled = true;
    
    // 发送请求
    console.log('Sending request to /api/chat');
    
    fetch('/api/chat', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
            message: message,
            session_id: currentSessionId,
            continue_topic_id: currentTopicId
        })
    })
    .then(function(response) {
        console.log('Response received:', response.status);
        if (!response.ok) {
            throw new Error('HTTP error! status: ' + response.status);
        }
        return response.json();
    })
    .then(function(data) {
        console.log('Data received:', data);
        console.log('Suggested topics:', data.suggested_topics);
        console.log('Current topic ID:', currentTopicId);
        
        // 检查响应数据是否有效
        if (!data || !data.response) {
            throw new Error('Invalid response data');
        }
        
        // 添加AI回复
        addMessage('assistant', data.response);
        currentSessionId = data.session_id;
        
        // 显示话题创建通知
        if (data.topic_created && topicCreatedNotice) {
            topicCreatedNotice.textContent = '✅ 已创建新话题: ' + data.topic_created.title;
            topicCreatedNotice.style.display = 'flex';
            setTimeout(function() {
                topicCreatedNotice.style.display = 'none';
            }, 3000);
            loadTopics();
        }
        
        // 显示推荐话题
        if (data.suggested_topics && data.suggested_topics.length > 0 && !currentTopicId && suggestedTopics) {
            console.log('Showing suggested topics:', data.suggested_topics.length);
            suggestedTopicsList.innerHTML = '';
            data.suggested_topics.forEach(function(topic) {
                var topicEl = document.createElement('div');
                topicEl.className = 'suggested-topic-item';
                var scorePercent = Math.round(topic.score * 100);
                topicEl.textContent = topic.title + ' (匹配度: ' + scorePercent + '%)';
                topicEl.onclick = function() {
                    currentTopicId = topic.id;
                    chatTitle.textContent = '话题: ' + topic.title;
                    suggestedTopics.style.display = 'none';
                    addMessage('system', '继续讨论话题: ' + topic.title);
                };
                suggestedTopicsList.appendChild(topicEl);
            });
            suggestedTopics.style.display = 'block';
        } else {
            console.log('Not showing suggested topics. Reason:', {
                hasSuggestions: !!(data.suggested_topics && data.suggested_topics.length > 0),
                suggestionsCount: data.suggested_topics ? data.suggested_topics.length : 0,
                hasCurrentTopic: !!currentTopicId,
                hasSuggestedTopicsEl: !!suggestedTopics
            });
        }
    })
    .catch(function(error) {
        console.error('Failed to send message:', error);
        addMessage('assistant', '抱歉，发生了错误，请重试。错误信息: ' + error.message);
    })
    .finally(function() {
        // 确保状态总是被重置
        isWaiting = false;
        if (loading) loading.classList.remove('show');
        if (sendBtn) sendBtn.disabled = false;
        console.log('Request completed, state reset');
    });
}

// 添加消息到聊天
function addMessage(role, content) {
    if (!chatMessages) return;
    
    try {
        var messageEl = document.createElement('div');
        messageEl.className = 'message ' + role;
        
        var roleText = role === 'user' ? '你' : role === 'assistant' ? 'AI' : '系统';
        var renderedContent;
        
        if (role === 'user') {
            renderedContent = escapeHtml(content).split('\n').join('<br>');
        } else {
            // 使用try-catch包裹marked.parse
            try {
                renderedContent = marked.parse(content);
            } catch (e) {
                console.error('Markdown parsing error:', e);
                renderedContent = escapeHtml(content).split('\n').join('<br>');
            }
        }
        
        messageEl.innerHTML = 
            '<div class="message-role">' + roleText + '</div>' +
            '<div class="message-content">' + renderedContent + '</div>';
        
        chatMessages.appendChild(messageEl);
        chatMessages.scrollTop = chatMessages.scrollHeight;
    } catch (e) {
        console.error('addMessage error:', e);
    }
}

// HTML转义
function escapeHtml(text) {
    var div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
}

// 暴露到全局作用域
window.startNewChat = startNewChat;
window.sendMessage = sendMessage;
window.continueTopic = continueTopic;

console.log('App.js loaded, functions exposed:', {
    startNewChat: typeof window.startNewChat,
    sendMessage: typeof window.sendMessage,
    continueTopic: typeof window.continueTopic
});
