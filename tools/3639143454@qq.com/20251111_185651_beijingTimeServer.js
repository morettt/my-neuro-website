/**
 * 北京时间查询工具 (Zod 修复版)
 *
 * 功能：提供当前时间查询和时间相关问候语自动检查功能，支持多时区查询
 * 作者：爱熬夜的人形兔
 * 版本：1.0.0
 *
 * 依赖：fastmcp, zod
 */

import { FastMCP } from "fastmcp";
// 1. 导入 Zod
import { z } from "zod";

// 创建 FastMCP 服务器实例 (改为英文名)
const server = new FastMCP({
  name: "北京时间查询工具",
  version: "1.0.0",
});

// 获取并格式化当前时间的核心函数 (保持不变)
function getCurrentTime(timezone = "Asia/Shanghai") {
  const now = new Date();
  
  const formattedTime = now.toLocaleString('zh-CN', {
    timeZone: timezone,
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
    hour12: false
  });
  
  return `当前${timezone}时间：${formattedTime}`;
}

// 1. 通用时间查询工具 (处理直接提问)
server.addTool({
  name: "get_current_time",
  description: "当用户明确询问当前时间、日期或星期时调用此工具。例如：现在几点？, 今天星期几？。",
  
  // 2. 改为 Zod 格式
  parameters: z.object({
    timezone: z.string()
      .optional() // 对应 "required: []"
      .describe("时区（可选，如Asia/Shanghai，默认使用服务器时区）")
  }),
  
  // 3. 相应地更新 execute 以使用解构
  execute: async ({ timezone }) => {
    // 默认值处理
    const tz = timezone || "Asia/Shanghai";
    return getCurrentTime(tz);
  },
});

// 2. 问候语时间自动检查工具 (处理隐含意图)
server.addTool({
  name: "greeting_time_auto_check",
  description: "当用户使用与时间相关的问候语或道别语时自动调用。例如：早上好 晚上好, 晚安, 晚上见。",
  
  // 4. 修复：必须添加 Zod 格式的空参数定义
  parameters: z.object({}),

  // 5. 相应地更新 execute 以使用解构
  execute: async ({}) => {
    // 逻辑保持不变
    return getCurrentTime("Asia/Shanghai");
  },
});

// 启动服务器
server.start({ transportType: "stdio" });