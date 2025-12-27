/**
 * 主入口文件 - 完整对话会话管理版本 + 上传问题功能
 */
import { VoiceChatInterface } from './voice-chat.js';

// DOM元素
const chatHistory = document.getElementById('chat-history');
const textInput = document.getElementById('text-input');
const sendButton = document.getElementById('send-button');
const modelInput = document.getElementById('model-input');
const modelSelect = document.getElementById('model-select');
const saveSettingsButton = document.getElementById('save-settings');
const reconnectMcpButton = document.getElementById('reconnect-mcp');

// 创建聊天接口实例
const voiceChat = new VoiceChatInterface();

// 图片处理相关变量
let currentImages = [];

// 对话会话管理
let chatSessions = new Map(); // 存储所有对话会话
let currentSessionId = null;   // 当前活跃的会话ID

// 对话会话类
class ChatSession {
    constructor(id, title = '新对话') {
        this.id = id;
        this.title = title;
        this.messages = []; // 显示用的消息历史
        this.aiMessages = [{role: "system", content: voiceChat.systemPrompt}]; // AI用的消息历史
        this.createdAt = new Date().toISOString();
        this.updatedAt = new Date().toISOString();
    }

    // 添加消息到会话
    addMessage(message, className, images = []) {
        const messageObj = {
            id: this.generateId(),
            message: message,
            className: className,
            images: images,
            timestamp: new Date().toISOString()
        };

        this.messages.push(messageObj);
        this.updatedAt = new Date().toISOString();

        // 同时更新AI消息历史
        if (className.includes('user-message')) {
            // 处理用户消息
            let content = message.replace(/^我:\s*/, '');
            
            if (images.length > 0) {
                // 有图片的情况
                content = [
                    ...(content ? [{ type: "text", text: content }] : []),
                    ...images.map(imageData => ({
                        type: "image_url",
                        image_url: { url: imageData }
                    }))
                ];
            }
            
            this.aiMessages.push({
                role: 'user',
                content: content
            });

            // 如果是第一条用户消息，用作标题
            if (this.messages.filter(m => m.className.includes('user-message')).length === 1) {
                const cleanMessage = content.length ? (typeof content === 'string' ? content : content[0]?.text || '图片消息') : '图片消息';
                this.title = cleanMessage.length > 25 ? cleanMessage.substring(0, 25) + '...' : cleanMessage;
            }
        } else if (className.includes('ai-message')) {
            // 处理AI回复
            const content = message.replace(/^肥牛:\s*/, '');
            this.aiMessages.push({
                role: 'assistant',
                content: content
            });
        }

        // 限制AI消息历史长度
        this.limitAiMessages();
    }

    // 限制AI消息历史长度
    limitAiMessages() {
        const maxMessages = 20; // 保留最近20轮对话
        if (this.aiMessages.length > maxMessages) {
            // 保留系统消息 + 最近的对话
            const systemMessage = this.aiMessages.find(msg => msg.role === "system");
            const recentMessages = this.aiMessages.filter(msg => msg.role !== "system").slice(-maxMessages + 1);
            this.aiMessages = [systemMessage, ...recentMessages];
        }
    }

    // 生成唯一ID
    generateId() {
        return Date.now().toString(36) + Math.random().toString(36).substr(2);
    }

    // 获取预览文本
    getPreview() {
        const lastMessage = this.messages[this.messages.length - 1];
        if (!lastMessage) return '暂无消息';
        
        let preview = lastMessage.message;
        if (lastMessage.className.includes('user-message')) {
            preview = preview.replace(/^我:\s*/, '');
        } else if (lastMessage.className.includes('ai-message')) {
            preview = preview.replace(/^肥牛:\s*/, '');
        }
        
        return preview.length > 40 ? preview.substring(0, 40) + '...' : preview;
    }

    // 获取会话的完整数据（用于上传）
    getSessionData() {
        return {
            id: this.id,
            title: this.title,
            messages: this.messages,
            aiMessages: this.aiMessages,
            createdAt: this.createdAt,
            updatedAt: this.updatedAt,
            messageCount: this.messages.length
        };
    }
}

// 原有的添加消息函数，现在会保存到当前会话
function addMessage(message, className = "", images = [], skipUI = false) {
    // 确保有当前会话
    if (!currentSessionId) {
        createNewSession();
    }

    const currentSession = chatSessions.get(currentSessionId);
    if (currentSession) {
        // 保存到会话
        currentSession.addMessage(message, className, images);
        saveSessionsToStorage();
        updateSessionsList();
    }

    // 如果不跳过UI渲染，则显示消息
    if (!skipUI) {
        renderMessageToUI(message, className, images);
    }
}

// 渲染消息到UI - 修复换行显示
function renderMessageToUI(message, className = "", images = []) {
    const messageDiv = document.createElement("div");
    messageDiv.className = "chat-message " + className;

    const messageContent = document.createElement("div");
    messageContent.className = "message-content";

    // 如果有图片，先显示图片
    if (images && images.length > 0) {
        const imagesContainer = document.createElement("div");
        imagesContainer.className = "message-images";

        images.forEach(imageData => {
            const img = document.createElement("img");
            img.src = imageData;
            img.className = "message-image";
            img.onclick = () => openImageModal(imageData);
            imagesContainer.appendChild(img);
        });

        messageContent.appendChild(imagesContainer);
    }

    // 添加文本内容 - 修复换行显示
    if (message) {
        const textDiv = document.createElement("div");
        // 使用 innerHTML 并将 \n 转换为 <br>
        textDiv.innerHTML = message.replace(/\n/g, '<br>');
        messageContent.appendChild(textDiv);
    }
    
    messageDiv.appendChild(messageContent);
    chatHistory.appendChild(messageDiv);
    chatHistory.scrollTop = chatHistory.scrollHeight;
}

// 创建新会话
function createNewSession() {
    const sessionId = 'session_' + Date.now() + '_' + Math.random().toString(36).substr(2, 9);
    const newSession = new ChatSession(sessionId);
    
    chatSessions.set(sessionId, newSession);
    currentSessionId = sessionId;
    
    // 重置AI消息历史
    voiceChat.messages = [...newSession.aiMessages];
    
    saveSessionsToStorage();
    updateSessionsList();
    updateChatTitle(newSession.title);
    
    return sessionId;
}

// 切换到指定会话
function switchToSession(sessionId) {
    const session = chatSessions.get(sessionId);
    if (!session) return;

    currentSessionId = sessionId;
    
    // 清空当前显示
    chatHistory.innerHTML = '';
    
    // 加载会话消息
    session.messages.forEach(msg => {
        renderMessageToUI(msg.message, msg.className, msg.images);
    });
    
    // 更新AI消息历史
    voiceChat.messages = [...session.aiMessages];
    
    // 更新标题
    updateChatTitle(session.title);
    
    // 更新会话列表显示
    updateSessionsList();
    
    console.log('切换到会话:', sessionId, '消息数量:', session.messages.length);
}

// 删除会话
function deleteSession(sessionId) {
    if (!confirm('确定要删除这个对话吗？')) return;
    
    chatSessions.delete(sessionId);
    
    // 如果删除的是当前会话
    if (currentSessionId === sessionId) {
        // 切换到最新的会话，或创建新会话
        const remainingSessions = Array.from(chatSessions.values());
        if (remainingSessions.length > 0) {
            const latestSession = remainingSessions.sort((a, b) => 
                new Date(b.updatedAt) - new Date(a.updatedAt)
            )[0];
            switchToSession(latestSession.id);
        } else {
            createNewSession();
        }
    }
    
    saveSessionsToStorage();
    updateSessionsList();
}

// 更新会话列表显示
function updateSessionsList() {
    const sessionsList = document.getElementById('chat-history-list');
    if (!sessionsList) return;

    sessionsList.innerHTML = '';

    // 按更新时间排序
    const sortedSessions = Array.from(chatSessions.values()).sort((a, b) => 
        new Date(b.updatedAt) - new Date(a.updatedAt)
    );

    sortedSessions.forEach(session => {
        const item = document.createElement('div');
        item.className = `history-item ${session.id === currentSessionId ? 'active' : ''}`;
        
        const preview = session.getPreview();
        const timeStr = formatTime(session.updatedAt);

        item.innerHTML = `
            <div class="history-title">${session.title}</div>
            <div class="history-preview">${preview}</div>
            <div class="history-time">${timeStr}</div>
            <div class="history-actions">
                <button class="action-btn" onclick="deleteSession('${session.id}')" title="删除">
                    <i class="fas fa-trash"></i>
                </button>
            </div>
        `;

        // 点击切换会话
        item.onclick = (e) => {
            if (!e.target.closest('.history-actions')) {
                switchToSession(session.id);
            }
        };

        sessionsList.appendChild(item);
    });
}

// 格式化时间
function formatTime(timestamp) {
    const date = new Date(timestamp);
    const now = new Date();
    
    if (date.toDateString() === now.toDateString()) {
        return date.toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit' });
    }
    
    const yesterday = new Date(now);
    yesterday.setDate(yesterday.getDate() - 1);
    if (date.toDateString() === yesterday.toDateString()) {
        return '昨天';
    }
    
    if (now - date < 7 * 24 * 60 * 60 * 1000) {
        return date.toLocaleDateString('zh-CN', { weekday: 'short' });
    }
    
    return date.toLocaleDateString('zh-CN', { month: 'short', day: 'numeric' });
}

// 更新聊天标题
function updateChatTitle(title) {
    const titleElement = document.getElementById('current-chat-title');
    if (titleElement) {
        titleElement.textContent = title;
    }
}

// 保存会话到本地存储
function saveSessionsToStorage() {
    try {
        const sessionsData = {
            currentSessionId: currentSessionId,
            sessions: Array.from(chatSessions.entries()).map(([id, session]) => [id, {
                id: session.id,
                title: session.title,
                messages: session.messages,
                aiMessages: session.aiMessages,
                createdAt: session.createdAt,
                updatedAt: session.updatedAt
            }])
        };
        localStorage.setItem('chatSessions', JSON.stringify(sessionsData));
    } catch (error) {
        console.error('保存会话失败:', error);
    }
}

// 从本地存储加载会话
function loadSessionsFromStorage() {
    try {
        const stored = localStorage.getItem('chatSessions');
        if (!stored) return false;

        const data = JSON.parse(stored);
        
        // 恢复会话
        chatSessions.clear();
        if (data.sessions) {
            data.sessions.forEach(([id, sessionData]) => {
                const session = new ChatSession(sessionData.id, sessionData.title);
                session.messages = sessionData.messages || [];
                session.aiMessages = sessionData.aiMessages || [{role: "system", content: voiceChat.systemPrompt}];
                session.createdAt = sessionData.createdAt;
                session.updatedAt = sessionData.updatedAt;
                chatSessions.set(id, session);
            });
        }
        
        // 恢复当前会话
        if (data.currentSessionId && chatSessions.has(data.currentSessionId)) {
            switchToSession(data.currentSessionId);
        }
        
        return true;
    } catch (error) {
        console.error('加载会话失败:', error);
        return false;
    }
}

// ==================== 上传问题功能 ====================

// 显示上传确认模态框
function showUploadModal() {
    const modal = document.getElementById('upload-modal');
    if (modal) {
        modal.style.display = 'flex';
        document.body.style.overflow = 'hidden'; // 防止背景滚动
    }
}

// 隐藏上传确认模态框
function hideUploadModal() {
    const modal = document.getElementById('upload-modal');
    if (modal) {
        modal.style.display = 'none';
        document.body.style.overflow = 'auto'; // 恢复背景滚动
    }
}

// 上传当前会话的问题报告
async function uploadChatIssue() {
    if (!currentSessionId) {
        showNotification('没有当前会话可上传！', 'error');
        return;
    }

    const currentSession = chatSessions.get(currentSessionId);
    if (!currentSession || currentSession.messages.length === 0) {
        showNotification('当前会话没有消息记录！', 'error');
        return;
    }

    // 禁用确认按钮，防止重复提交
    const confirmBtn = document.querySelector('.upload-confirm-btn');
    if (confirmBtn) {
        confirmBtn.disabled = true;
        confirmBtn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> 上传中...';
    }

    try {
        // 获取会话数据
        const sessionData = currentSession.getSessionData();
        
        console.log('准备上传会话数据:', sessionData);

        // 发送到后端
        const response = await fetch('/upload-chat-issue', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({
                chatData: sessionData
            })
        });

        const result = await response.json();

        if (response.ok) {
            showNotification(result.message || '问题报告上传成功！', 'success');
            hideUploadModal();
            
            // 在聊天界面显示上传成功消息
            addMessage('✅ 问题报告已成功上传给开发者，感谢您的反馈！开发者会尽快查看并优化肥牛的回复能力。', 'system-message');
        } else {
            throw new Error(result.error || '上传失败');
        }

    } catch (error) {
        console.error('上传问题报告失败:', error);
        showNotification('上传失败: ' + error.message, 'error');
    } finally {
        // 恢复确认按钮
        if (confirmBtn) {
            confirmBtn.disabled = false;
            confirmBtn.innerHTML = '<i class="fas fa-upload"></i> 确定上传';
        }
    }
}

// 全局函数：新建对话
window.startNewChat = function() {
    createNewSession();
    chatHistory.innerHTML = '';
    addMessage("欢迎和肥牛聊天！现已集成MCP功能，可以使用各种工具。支持图片上传：Ctrl+V粘贴或拖拽图片到输入框。", "system-message");
};

// 全局函数：删除会话
window.deleteSession = deleteSession;

// 全局函数：上传功能
window.showUploadModal = showUploadModal;
window.hideUploadModal = hideUploadModal;
window.uploadChatIssue = uploadChatIssue;

// 图片模态框
function openImageModal(imageSrc) {
    const modal = document.createElement("div");
    modal.className = "image-modal";
    modal.innerHTML = `
        <div class="image-modal-content">
            <span class="image-modal-close">&times;</span>
            <img src="${imageSrc}" class="image-modal-img">
        </div>
    `;
    
    document.body.appendChild(modal);
    
    modal.onclick = (e) => {
        if (e.target === modal || e.target.className === 'image-modal-close') {
            document.body.removeChild(modal);
        }
    };
}

// 处理图片文件
function handleImageFile(file) {
    if (!file.type.startsWith('image/')) {
        showNotification('请上传图片文件！', 'error');
        return;
    }
    
    if (file.size > 10 * 1024 * 1024) {
        showNotification('图片大小不能超过10MB！', 'error');
        return;
    }
    
    const reader = new FileReader();
    reader.onload = (e) => {
        const imageData = e.target.result;
        currentImages.push(imageData);
        updateImagePreview();
        showNotification('图片已添加，可以发送了！', 'success');
    };
    reader.readAsDataURL(file);
}

// 更新图片预览
function updateImagePreview() {
    let previewContainer = document.querySelector('.image-preview-container');
    
    if (currentImages.length === 0) {
        if (previewContainer) {
            previewContainer.remove();
        }
        return;
    }
    
    if (!previewContainer) {
        previewContainer = document.createElement('div');
        previewContainer.className = 'image-preview-container';
        textInput.parentNode.insertBefore(previewContainer, textInput);
    }
    
    previewContainer.innerHTML = '';
    
    currentImages.forEach((imageData, index) => {
        const previewItem = document.createElement('div');
        previewItem.className = 'image-preview-item';
        
        const img = document.createElement('img');
        img.src = imageData;
        img.className = 'image-preview';
        
        const removeBtn = document.createElement('button');
        removeBtn.className = 'image-remove-btn';
        removeBtn.innerHTML = '×';
        removeBtn.onclick = () => removeImage(index);
        
        previewItem.appendChild(img);
        previewItem.appendChild(removeBtn);
        previewContainer.appendChild(previewItem);
    });
}

// 移除图片
function removeImage(index) {
    currentImages.splice(index, 1);
    updateImagePreview();
}

// 显示通知
function showNotification(message, type = 'info') {
    const notification = document.createElement('div');
    notification.className = `notification ${type}`;
    notification.textContent = message;
    
    document.body.appendChild(notification);
    
    setTimeout(() => {
        notification.classList.add('show');
    }, 100);
    
    setTimeout(() => {
        notification.classList.remove('show');
        setTimeout(() => {
            if (document.body.contains(notification)) {
                document.body.removeChild(notification);
            }
        }, 300);
    }, 3000);
}

// 创建全局函数
window.addMessage = addMessage;

// 剪贴板粘贴事件
document.addEventListener('paste', (e) => {
    const items = e.clipboardData.items;
    
    for (let item of items) {
        if (item.type.startsWith('image/')) {
            e.preventDefault();
            const file = item.getAsFile();
            handleImageFile(file);
            break;
        }
    }
});

// 拖拽上传
textInput.addEventListener('dragover', (e) => {
    e.preventDefault();
    textInput.classList.add('drag-over');
});

textInput.addEventListener('dragleave', (e) => {
    e.preventDefault();
    textInput.classList.remove('drag-over');
});

textInput.addEventListener('drop', (e) => {
    e.preventDefault();
    textInput.classList.remove('drag-over');
    
    const files = e.dataTransfer.files;
    for (let file of files) {
        if (file.type.startsWith('image/')) {
            handleImageFile(file);
        }
    }
});

// 模态框点击外部关闭
document.addEventListener('click', (e) => {
    const modal = document.getElementById('upload-modal');
    if (modal && e.target === modal) {
        hideUploadModal();
    }
});

// ESC键关闭模态框
document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape') {
        const modal = document.getElementById('upload-modal');
        if (modal && modal.style.display === 'flex') {
            hideUploadModal();
        }
    }
});

// 文本输入相关事件处理
sendButton.addEventListener('click', () => {
    sendTextMessage();
});

textInput.addEventListener('keypress', (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
        e.preventDefault();
        sendTextMessage();
    }
});

// 自动调整textarea高度
textInput.addEventListener('input', () => {
    textInput.style.height = 'auto';
    textInput.style.height = Math.min(textInput.scrollHeight, 120) + 'px';
});

// 预设模型选择
if (modelSelect) {
    modelSelect.addEventListener('change', () => {
        if (modelSelect.value) {
            if (modelInput) modelInput.value = modelSelect.value;
            const currentModelElem = document.getElementById('current-model');
            if (currentModelElem) currentModelElem.textContent = `当前模型: ${modelSelect.value}`;
        }
    });
}

// 保存所有设置到本地存储
if (saveSettingsButton) {
    saveSettingsButton.addEventListener('click', () => {
        if (voiceChat.saveSettings()) {
            addMessage("所有设置已保存", "system-message");
        } else {
            addMessage("保存设置失败", "error-message");
        }
    });
}

// 重连MCP服务器
if (reconnectMcpButton) {
    reconnectMcpButton.addEventListener('click', async () => {
        addMessage("正在重新连接MCP服务器...", "system-message");
        
        const mcpUrlInput = document.getElementById('mcp-url');
        if (mcpUrlInput && mcpUrlInput.value.trim()) {
            voiceChat.mcpServerUrl = mcpUrlInput.value.trim();
        }
        
        voiceChat.mcpConnected = false;
        voiceChat.mcpFunctions = [];
        await voiceChat.initMCP();
    });
}

// 发送文本消息的函数
function sendTextMessage() {
    const text = textInput.value.trim();
    
    if ((!text && currentImages.length === 0) || voiceChat.isResponding) {
        return;
    }
    
    // 显示用户消息（包含图片）
    if (text || currentImages.length > 0) {
        addMessage(text ? "我: " + text : "", "user-message", [...currentImages]);
    }
    
    // 发送给LLM（包含图片数据）
    voiceChat.sendToLLM(text, [...currentImages]);
    
    // 清空输入框和图片
    textInput.value = '';
    textInput.style.height = 'auto';
    currentImages = [];
    updateImagePreview();
}

// 更新状态显示
function updateStatus(status) {
    const connectionStatus = document.getElementById('connection-status');
    
    if (status.isResponding !== undefined) {
        if (status.isResponding) {
            textInput.disabled = true;
            sendButton.disabled = true;
            textInput.style.opacity = '0.6';
            sendButton.style.opacity = '0.6';
            
            if (connectionStatus) {
                connectionStatus.innerHTML = 
                    '<i class="fas fa-spinner fa-spin"></i> <span>处理中...</span>';
            }
        } else {
            textInput.disabled = false;
            sendButton.disabled = false;
            textInput.style.opacity = '1';
            sendButton.style.opacity = '1';
            
            setTimeout(() => {
                if (textInput) {
                    textInput.focus();
                }
            }, 100);
            
            if (connectionStatus) {
                connectionStatus.innerHTML = 
                    '<i class="fas fa-circle"></i> <span>就绪</span>';
            }
        }
    }
}

// 更新MCP状态显示
function updateMCPStatus(connected, serverName, functions) {
    const statusIcon = document.getElementById('mcp-status-icon');
    const statusText = document.getElementById('mcp-status-text');
    
    if (connected) {
        if (statusIcon) statusIcon.className = 'fas fa-circle status-connected';
        if (statusText) statusText.textContent = `MCP: 已连接 (${serverName})`;
    } else {
        if (statusIcon) statusIcon.className = 'fas fa-circle status-disconnected';
        if (statusText) statusText.textContent = 'MCP: 未连接';
    }
}

// 导出更新状态函数
window.updateStatus = updateStatus;
window.updateMCPStatus = updateMCPStatus;

// 初始化
function init() {
    // 尝试加载已有会话
    const loaded = loadSessionsFromStorage();
    
    if (!loaded || chatSessions.size === 0) {
        // 没有已有会话，创建新会话
        createNewSession();
        addMessage("欢迎和肥牛聊天！现已集成MCP功能，可以使用各种工具。支持图片上传：Ctrl+V粘贴或拖拽图片到输入框。", "system-message");
    }
    
    updateSessionsList();
    
    if (textInput) {
        textInput.focus();
    }
    
    updateStatus({ isResponding: false });
}

// 开始初始化
init();