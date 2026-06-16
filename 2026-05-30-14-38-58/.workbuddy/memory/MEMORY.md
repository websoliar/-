# MEMORY.md - 长期记忆

## 用户背景
- 开发者，正在构建法律咨询 AI Agent 项目"晓律通"
- 已将 Agent 发布在元器平台
- 后端通过 Delilegal API 实现法律案例检索
- 后端运行在 `http://localhost:8000`，核心接口 `POST /optimize`

## 项目信息
- **项目名称**：晓律通（Xiaolutong）
- **前端文件**：`xiaolutong.html`（单文件，独立运行）
- **技术栈偏好**：React 18+ / Vite / Tailwind / shadcn/ui（复杂应用），纯 HTML 单文件（快速原型/demo）
- **API 规范**：
  - 请求字段：`user_question`, `mode` ("fast"/"deep"), `session_id`
  - 响应字段：`optimized_answer`, `source`, `session_id`, `used_fallback`
  - `source === "need_more_info"` → 追问，不清 session
  - `used_fallback === true` → 显示兜底提示

## 用户偏好
- 只要纯代码块，不要额外解释
- 工作风格严谨，注重细节，使用分点列表描述需求
- 习惯将复杂工作流拆解为独立代码节点逐步实现
- 指定技术约束时明确（"必须遵循技术栈"）

## 近期动态（2026-05-30）
- 生成了晓律通完整前端 HTML 单文件（xiaolutong.html）
