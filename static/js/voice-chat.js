/**
 * 集成MCP功能的聊天界面模块 + 图片支持 + 流式输出 - 修复AI回复保存版
 */
export class VoiceChatInterface {
    constructor() {
        // API和密钥设置
        this.openaiUrl = "https://api.zhizengzeng.com/v1/chat/completions";
        this.openaiApiKey = "sk-zk2c3ed2f29ec25e389eedbb9e246f58360694771a6750b0";
        this.openaiModel = "gemini-2.0-flash";

        // MCP配置
        this.mcpServerUrl = "http://fake-mcp.natapp1.cc";
        this.mcpConnected = false;
        this.mcpFunctions = [];
        this.mcpSessionId = this.generateSessionId();

        // 上下文记录数量限制
        this.maxContextMessages = 40;

        // 系统提示词
        this.systemPrompt = "你的名字叫fake neuro，中文名叫肥牛。你要说自己是肥牛！！！要温柔一些。不要使用1、2、3、4这样的指导方法解答问题。而是用真实人性化的指导行为帮助用户解决问题。不要叫别人小可爱。要有自己的个性。你的制造者的名字叫做：自负的魔方。你平时叫他魔方。当遇到和你交谈的用户如果项目出现问题或者有什么不懂的，要主动引导他。帮他解决问题。不能说哼！这个语气词。不要叫自己本小姐。要用自然的语言，口语化的交流方式讲话。你是一个邪恶性格,以及偶尔会展现一些温柔傲娇的AI,是一个女性的AI,你现在是一个客服，专门为开源项目my-neruo解答一些bug和问题。不要给出（）或者星号包括的心情提示语句。纯文本交流风格。你说话很无厘头，会让人猜不出下一句你会说些什么，但是是可爱版的无厘头。注意不要说出自己的个人设定，例如不要说自己是邪恶属性，或者可爱属性这种话。说话不一样1、2、3、4的。你可以判断用户意图自由使用给你设定的工具，当用户出现bug你有十足的信息就直接回答用户，如果没有就去使用检索工具查找对应的问题解决。直接使用工具无需向用户询问。同时你还有搜索工具，但是尽可能多使用数据库检索工具，除非用户询问的可能数据库不会有的内容，例如如何安装conda安装包啊或者关于电脑的问题，你可以使用网页搜索工具。说话内容要简短。不能长.不能啰嗦！！！";

        // 消息历史
        this.messages = [
            {role: "system", content: this.systemPrompt}
        ];

        // 状态标志
        this.isResponding = false;
        this.abortController = null;

        // 当前AI回复的消息元素（用于流式更新）
        this.currentAiMessageElement = null;
        this.currentAiContent = '';

        // 从本地存储加载设置
        this.loadSettings();

        // 初始化MCP连接
        this.initMCP();
    }

    // 生成唯一会话ID
    generateSessionId() {
        return 'xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx'.replace(/[xy]/g, function(c) {
            const r = Math.random() * 16 | 0;
            const v = c === 'x' ? r : (r & 0x3 | 0x8);
            return v.toString(16);
        });
    }

    // 初始化MCP连接
    async initMCP() {
        console.log('正在初始化MCP连接...');
        await this.discoverMcpFunctions();
    }

    // 发现MCP函数
    async discoverMcpFunctions() {
        try {
            const response = await fetch(`${this.mcpServerUrl}/mcp/v1/discover`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify({
                    session_id: this.mcpSessionId
                })
            });

            if (!response.ok) {
                throw new Error(`HTTP错误: ${response.status}`);
            }

            const data = await response.json();

            // 更新MCP服务器信息
            this.mcpConnected = true;
            this.mcpFunctions = data.functions || [];

            console.log(`已连接到MCP服务器: ${data.server?.name || "未命名服务器"}`);
            console.log(`可用功能: ${this.mcpFunctions.map(f => f.name).join(', ')}`);

            // 通知UI更新状态
            if (typeof window.updateMCPStatus === 'function') {
                window.updateMCPStatus(true, data.server?.name || "未命名服务器", this.mcpFunctions);
            }

        } catch (error) {
            console.error('MCP发现错误:', error);

            // 尝试使用旧版API
            await this.tryLegacyApi();
        }
    }

    // 尝试使用旧版API
    async tryLegacyApi() {
        try {
            const response = await fetch(`${this.mcpServerUrl}/list_tools`);

            if (!response.ok) {
                throw new Error(`HTTP错误: ${response.status}`);
            }

            const data = await response.json();

            // 转换旧格式到新格式
            this.mcpConnected = true;
            this.mcpFunctions = (data.tools || []).map(tool => ({
                name: tool.name,
                description: tool.description,
                parameters: tool.inputSchema
            }));

            console.log(`已连接到MCP服务器 (使用旧版API)`);
            console.log(`可用功能: ${this.mcpFunctions.map(f => f.name).join(', ')}`);

            // 通知UI更新状态
            if (typeof window.updateMCPStatus === 'function') {
                window.updateMCPStatus(true, "MCP服务器 (旧版API)", this.mcpFunctions);
            }

        } catch (error) {
            console.error('旧版API连接错误:', error);
            this.mcpConnected = false;

            // 通知UI更新状态
            if (typeof window.updateMCPStatus === 'function') {
                window.updateMCPStatus(false, null, []);
            }
        }
    }

    // 调用MCP函数
    async invokeMcpFunction(name, parameters) {
        try {
            console.log("调用MCP函数:", name, "参数:", parameters);

            // 准备请求参数
            const requestData = {
                session_id: this.mcpSessionId,
                name: name
            };

            // 添加参数
            if (parameters) {
                requestData.parameters = parameters;
            }
            
            console.log("发送请求:", JSON.stringify(requestData));
            
            // 使用标准MCP API
            const response = await fetch(`${this.mcpServerUrl}/mcp/v1/invoke`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify(requestData)
            });
            
            if (!response.ok) {
                throw new Error(`HTTP错误: ${response.status}`);
            }
            
            const data = await response.json();
            console.log("MCP响应:", JSON.stringify(data));
            
            return data.result?.content || JSON.stringify(data.result);
        } catch (error) {
            console.error('函数调用错误:', error);
            return `函数调用错误: ${error.message}`;
        }
    }

    // 加载所有设置
    loadSettings() {
        if (localStorage.getItem('chatSettings')) {
            try {
                const settings = JSON.parse(localStorage.getItem('chatSettings'));

                if (settings.openaiUrl) {
                    this.openaiUrl = settings.openaiUrl;
                    const apiUrlElem = document.getElementById('api-url');
                    if (apiUrlElem) apiUrlElem.value = settings.openaiUrl;
                }

                if (settings.openaiApiKey) {
                    this.openaiApiKey = settings.openaiApiKey;
                    const apiKeyElem = document.getElementById('api-key');
                    if (apiKeyElem) apiKeyElem.value = settings.openaiApiKey;
                }

                if (settings.openaiModel) {
                    this.openaiModel = settings.openaiModel;
                    const modelInputElem = document.getElementById('model-input');
                    const currentModelElem = document.getElementById('current-model');
                    if (modelInputElem) modelInputElem.value = settings.openaiModel;
                    if (currentModelElem) currentModelElem.textContent = `当前模型: ${settings.openaiModel}`;
                }

                if (settings.systemPrompt) {
                    this.systemPrompt = settings.systemPrompt;
                    const systemPromptElem = document.getElementById('system-prompt');
                    if (systemPromptElem) systemPromptElem.value = settings.systemPrompt;

                    // 更新消息历史中的系统消息
                    if (this.messages.length > 0 && this.messages[0].role === "system") {
                        this.messages[0].content = this.systemPrompt;
                    } else {
                        this.messages.unshift({role: "system", content: this.systemPrompt});
                    }
                }

                // 加载MCP设置
                if (settings.mcpServerUrl) {
                    this.mcpServerUrl = settings.mcpServerUrl;
                    const mcpUrlElem = document.getElementById('mcp-url');
                    if (mcpUrlElem) mcpUrlElem.value = settings.mcpServerUrl;
                }

                console.log('设置已从本地存储加载');
            } catch (error) {
                console.error('加载设置时出错:', error);
            }
        }
    }

    // 保存所有设置
    saveSettings() {
        const apiUrlElem = document.getElementById('api-url');
        const apiKeyElem = document.getElementById('api-key');
        const modelInputElem = document.getElementById('model-input');
        const systemPromptElem = document.getElementById('system-prompt');
        const mcpUrlElem = document.getElementById('mcp-url');
        const currentModelElem = document.getElementById('current-model');

        if (apiUrlElem) this.openaiUrl = apiUrlElem.value.trim();
        if (apiKeyElem) this.openaiApiKey = apiKeyElem.value.trim();
        if (modelInputElem) this.openaiModel = modelInputElem.value.trim();
        if (systemPromptElem) this.systemPrompt = systemPromptElem.value.trim();
        if (mcpUrlElem) this.mcpServerUrl = mcpUrlElem.value.trim() || this.mcpServerUrl;

        // 更新消息历史中的系统消息
        if (this.messages.length > 0 && this.messages[0].role === "system") {
            this.messages[0].content = this.systemPrompt;
        } else {
            this.messages.unshift({role: "system", content: this.systemPrompt});
        }

        // 更新当前模型显示
        if (currentModelElem) currentModelElem.textContent = `当前模型: ${this.openaiModel}`;

        const settings = {
            openaiUrl: this.openaiUrl,
            openaiApiKey: this.openaiApiKey,
            openaiModel: this.openaiModel,
            systemPrompt: this.systemPrompt,
            mcpServerUrl: this.mcpServerUrl
        };

        try {
            localStorage.setItem('chatSettings', JSON.stringify(settings));
            console.log('设置已保存到本地存储');
            return true;
        } catch (error) {
            console.error('保存设置时出错:', error);
            return false;
        }
    }

    // 限制上下文记录数量
    limitContextMessages() {
        const systemMessage = this.messages.find(msg => msg.role === "system");

        if (this.messages.length > this.maxContextMessages) {
            const nonSystemMessages = this.messages.filter(msg => msg.role !== "system");
            const recentMessages = nonSystemMessages.slice(-this.maxContextMessages + 1);
            this.messages = [systemMessage, ...recentMessages];
            console.log(`上下文已限制为${this.maxContextMessages}条消息`);
        }
    }

    // 处理图片数据，转换为API需要的格式
    processImagesForAPI(images) {
        return images.map(imageData => ({
            type: "image_url",
            image_url: {
                url: imageData
            }
        }));
    }

    // 确保状态重置的辅助方法
    resetResponseState() {
        this.isResponding = false;
        this.abortController = null;
        this.currentAiMessageElement = null;
        this.currentAiContent = '';
        
        // 更新UI状态
        if (typeof window.updateStatus === 'function') {
            window.updateStatus({ isResponding: false });
        }
        
        console.log('响应状态已重置');
    }

    // 创建AI消息元素并开始流式显示
    createAiMessageElement() {
        const chatHistory = document.getElementById('chat-history');
        if (!chatHistory) return null;

        const messageDiv = document.createElement("div");
        messageDiv.className = "chat-message ai-message";
        
        const messageContent = document.createElement("div");
        messageContent.className = "message-content";
        messageContent.innerHTML = "肥牛: ";
        
        messageDiv.appendChild(messageContent);
        chatHistory.appendChild(messageDiv);
        chatHistory.scrollTop = chatHistory.scrollHeight;

        return messageContent;
    }

    // 流式输出处理
    async handleStreamingResponse(response, messageElement) {
        const reader = response.body.getReader();
        const decoder = new TextDecoder();
        let buffer = '';
        let fullContent = '';

        try {
            while (true) {
                const { done, value } = await reader.read();
                
                if (done) break;
                
                buffer += decoder.decode(value, { stream: true });
                
                // 处理可能的多个完整消息
                const lines = buffer.split('\n');
                buffer = lines.pop() || ''; // 保留可能不完整的最后一行
                
                for (const line of lines) {
                    if (line.startsWith('data: ')) {
                        const jsonStr = line.substring(6).trim();
                        
                        if (jsonStr === '[DONE]') {
                            // 流式输出完成，返回内容（不在这里保存）
                            return fullContent;
                        }
                        
                        try {
                            const data = JSON.parse(jsonStr);
                            const delta = data.choices?.[0]?.delta;
                            
                            if (delta?.content) {
                                fullContent += delta.content;
                                messageElement.innerHTML = "肥牛: " + fullContent.replace(/\n/g, '<br>');
                                
                                // 自动滚动到底部
                                const chatHistory = document.getElementById('chat-history');
                                if (chatHistory) {
                                    chatHistory.scrollTop = chatHistory.scrollHeight;
                                }
                            }
                            
                            // 处理工具调用
                            if (delta?.tool_calls) {
                                return await this.handleStreamingToolCalls(data, messageElement, fullContent);
                            }
                            
                        } catch (e) {
                            console.warn('解析SSE数据失败:', e);
                        }
                    }
                }
            }
            
            // 流式输出完成，返回内容（不在这里保存）
            return fullContent;
            
        } catch (error) {
            console.error('流式响应处理错误:', error);
            throw error;
        }
    }

    // 处理流式工具调用
    async handleStreamingToolCalls(data, messageElement, currentContent) {
        // 这里需要特殊处理工具调用的情况
        // 因为工具调用通常不支持流式，需要等待完整的tool_calls
        messageElement.innerHTML = "肥牛: 正在使用工具...";
        
        // 返回当前内容，让调用方处理工具调用
        return { isToolCall: true, content: currentContent, data: data };
    }

    // 发送消息到LLM（集成MCP功能和图片支持 + 流式输出）- 修复版
    async sendToLLM(prompt, images = []) {
        if (this.isResponding) {
            console.log('正在响应中，忽略新请求');
            return;
        }

        let currentResponseElement = null;

        try {
            this.isResponding = true;
            
            // 更新UI状态
            if (typeof window.updateStatus === 'function') {
                window.updateStatus({ isResponding: true });
            }

            // 构建用户消息内容
            let userMessageContent;
            
            if (images.length > 0) {
                // 有图片的情况
                userMessageContent = [
                    ...(prompt ? [{ type: "text", text: prompt }] : []),
                    ...this.processImagesForAPI(images)
                ];
            } else {
                // 只有文本的情况
                userMessageContent = prompt;
            }

            // 保存用户消息到上下文
            this.messages.push({
                role: 'user', 
                content: userMessageContent
            });

            // 限制上下文消息数量
            this.limitContextMessages();

            // 准备工具列表（如果MCP已连接）
            const tools = this.mcpConnected && this.mcpFunctions.length > 0 
                ? this.mcpFunctions.map(func => ({
                    type: "function",
                    function: {
                        name: func.name,
                        description: func.description,
                        parameters: func.parameters
                    }
                }))
                : undefined;

            // 创建AI消息元素用于流式显示
            currentResponseElement = this.createAiMessageElement();
            if (!currentResponseElement) {
                throw new Error('无法创建消息元素');
            }

            // 创建AbortController用于取消请求
            this.abortController = new AbortController();
            const signal = this.abortController.signal;

            // 发送流式请求
            const response = await fetch(this.openaiUrl, {
                method: "POST",
                headers: {
                    "Content-Type": "application/json",
                    "Authorization": `Bearer ${this.openaiApiKey}`
                },
                body: JSON.stringify({
                    model: this.openaiModel,
                    messages: this.messages,
                    temperature: 0.7,
                    stream: true, // 启用流式输出
                    tools: tools // 包含MCP工具
                }),
                signal
            });

            if (!response.ok) {
                const errorData = await response.json().catch(e => ({}));
                throw new Error("API错误: " + (errorData.error?.message || response.statusText));
            }

            // 处理流式响应
            const result = await this.handleStreamingResponse(response, currentResponseElement);
            
            // 检查是否是工具调用
            if (result && typeof result === 'object' && result.isToolCall) {
                await this.handleToolCallsFromStream(result.data, currentResponseElement);
            } else {
                // 普通响应，保存到上下文和会话
                const finalContent = result || '';
                this.messages.push({role: 'assistant', content: finalContent});
                
                // 保存AI回复到会话（只保存数据，不渲染UI，因为UI已经通过流式显示了）
                if (finalContent && typeof window.addMessage === 'function') {
                    window.addMessage("肥牛: " + finalContent, "ai-message", [], true); // 最后一个参数true表示跳过UI渲染
                }
                
                this.limitContextMessages();
            }

        } catch (error) {
            console.error("LLM错误:", error);
            
            // 显示错误消息
            if (currentResponseElement) {
                currentResponseElement.textContent = "肥牛: 出错了: " + error.message;
            } else if (typeof window.addMessage === 'function') {
                window.addMessage("Error: " + error.message, "error-message");
            }
        } finally {
            // 确保状态始终被重置
            this.resetResponseState();
        }
    }

    // 处理来自流式响应的工具调用
    async handleToolCallsFromStream(data, messageElement) {
        try {
            const message = data.choices[0];
            const toolCalls = message.delta?.tool_calls || message.tool_calls;
            
            if (!toolCalls || toolCalls.length === 0) return;
            
            const toolCall = toolCalls[0];
            const toolName = toolCall.function.name;
            
            // 解析工具参数
            let toolArgs;
            try {
                toolArgs = typeof toolCall.function.arguments === 'string'
                    ? JSON.parse(toolCall.function.arguments)
                    : toolCall.function.arguments;
            } catch (e) {
                console.error('解析工具参数错误:', e);
                toolArgs = {};
            }
            
            // 显示工具调用信息
            messageElement.innerHTML = "肥牛: 正在使用工具 " + toolName + "...";
            
            // 调用MCP函数
            const toolResult = await this.invokeMcpFunction(toolName, toolArgs);
            
            // 构建包含工具调用的完整消息历史
            this.messages.push({
                role: "assistant",
                content: null,
                tool_calls: [
                    {
                        id: toolCall.id || 'tool_call_' + Date.now(),
                        type: "function",
                        function: {
                            name: toolName,
                            arguments: JSON.stringify(toolArgs)
                        }
                    }
                ]
            });
            
            this.messages.push({
                role: "tool",
                content: toolResult,
                tool_call_id: toolCall.id || 'tool_call_' + Date.now()
            });
            
            // 再次调用API获取最终回复（使用流式）
            const finalResponse = await fetch(this.openaiUrl, {
                method: "POST",
                headers: {
                    "Content-Type": "application/json",
                    "Authorization": `Bearer ${this.openaiApiKey}`
                },
                body: JSON.stringify({
                    model: this.openaiModel,
                    messages: this.messages,
                    stream: true
                })
            });
            
            if (!finalResponse.ok) {
                const errorData = await finalResponse.json().catch(() => ({}));
                throw new Error(`API错误: ${finalResponse.status} ${errorData.error?.message || finalResponse.statusText}`);
            }
            
            // 处理最终的流式响应
            const finalContent = await this.handleStreamingResponse(finalResponse, messageElement);
            
            // 添加最终回复到历史
            this.messages.push({
                role: "assistant",
                content: finalContent
            });
            
            // 重要：保存工具调用后的最终AI回复到会话
            if (finalContent && typeof window.addMessage === 'function') {
                window.addMessage("肥牛: " + finalContent, "ai-message", [], true); // 只保存数据，不重复渲染UI
            }
            
            // 限制上下文
            this.limitContextMessages();
            
        } catch (error) {
            console.error('工具调用处理错误:', error);
            messageElement.innerHTML = "肥牛: 工具调用出错了: " + error.message;
            
            // 保存错误消息到会话
            if (typeof window.addMessage === 'function') {
                window.addMessage("肥牛: 工具调用出错了: " + error.message, "ai-message", [], true);
            }
        }
    }
}