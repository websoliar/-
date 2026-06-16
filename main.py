# main.py
import re
import uuid
import asyncio
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Optional, Dict
import logging

from retrieval import deli_search_l1, deli_search_l2, deli_search_l3, format_retrieval_result
from llm_client import call_llm
from yuanqi_client import call_yuanqi_agent, extract_yuanqi_answer
from intent_utils import extract_legal_elements, is_info_sufficient_for_legal

app = FastAPI(title="晓律通后处理智能体", version="1.0.0")
logging.basicConfig(level=logging.INFO)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

sessions: Dict[str, dict] = {}

class OptimizeRequest(BaseModel):
    user_question: str
    session_id: Optional[str] = None
    mode: str = "fast"

class OptimizeResponse(BaseModel):
    optimized_answer: str
    used_fallback: bool = False
    source: str = "yuanqi"
    session_id: str = ""

def get_or_create_session(session_id: Optional[str]) -> str:
    if session_id and session_id in sessions:
        return session_id
    new_id = str(uuid.uuid4())
    sessions[new_id] = {"pending": False, "question": ""}
    return new_id

# ---------- 分级检索 ----------
async def enhance_with_retrieval(original_answer: str, user_q: str):
    result = await deli_search_l2(user_q)
    if result and format_retrieval_result(result):
        logging.info("✅ L2 检索成功")
        return format_retrieval_result(result) + "\n\n" + original_answer, "l2"
    result = await deli_search_l1(user_q)
    if result and format_retrieval_result(result):
        logging.info("✅ L1 检索成功")
        return format_retrieval_result(result) + "\n\n" + original_answer, "l1"
    result = await deli_search_l3(user_q)
    if result and format_retrieval_result(result):
        logging.info("✅ L3 检索成功")
        return format_retrieval_result(result) + "\n\n" + original_answer, "l3"
    logging.info("⚠️ 所有检索失败，进入 L4 兜底")
    try:
        prompt = f"""你是一位专业的法律顾问。虽然没有检索到与用户问题完全匹配的具体法条，但请基于法律基本原则和通用法律知识，为用户提供有逻辑的解答。

用户问题：{user_q}

请按以下结构回答：
1. **适用依据**：说明所依据的法律原则或通用规则（无具体法条时标注“基于通用法理”），**不得编造条文**。
2. **推理过程**：结合用户描述的事实进行逻辑分析。
3. **核心结论**：给出确定性或倾向性判断。
4. **风险提示**：包括通用提示和专项提示。
5. **落地建议**：提供合法、可操作的建议步骤。

请用通俗语言，保持专业逻辑。"""
        llm_answer = await call_llm([{"role": "user", "content": prompt}], temperature=0.3, max_tokens=2000)
        fallback_text = f"【法律参考】\n{llm_answer}\n\n"
        return fallback_text + original_answer, "l4"
    except Exception as e:
        logging.error(f"L4 调用失败: {e}")
        return original_answer, "yuanqi"

# ---------- 快速模式：自我辩论 ----------
async def self_debate(enhanced_text: str, user_q: str) -> str:
    law_section = re.search(r'【相关法规】(.*?)(?:\n【相关案例】|$)', enhanced_text, re.DOTALL)
    case_section = re.search(r'【相关案例】(.*?)$', enhanced_text, re.DOTALL)
    law_content = law_section.group(1).strip() if law_section else "无"
    case_content = case_section.group(1).strip() if case_section else "无"
    material = f"【相关法规】\n{law_content}\n\n【相关案例】\n{case_content}" if law_content != "无" or case_content != "无" else "（未检索到具体法规，将基于通用法律原则分析）"

    is_labor = any(kw in user_q for kw in ["工资", "拖欠", "劳动仲裁", "经济补偿", "辞退", "加班费", "劳动合同"])
    labor_instruction = ""
    if is_labor:
        labor_instruction = """

【劳动争议领域特别注意事项（必须严格遵守）】
1. **劳动仲裁时效**：表述为“从每期工资应发未发之日分别计算；实务中普遍从劳动关系解除或终止之日起算1年，更有利于劳动者。”
2. **平均工资定义**：计算经济补偿的工资基数为“前12个月的平均应得工资（包括基本工资、奖金、津贴、补贴等全部货币性收入）”。
3. **被迫解除通知**：在落地建议中必须强调：解除通知必须明确写明“因公司长期拖欠工资，依据《劳动合同法》第38条被迫解除劳动关系”，并留存送达证据。"""

    prompt = f"""你是一位法律AI助手，必须严格遵循以下原则：
1. 法律优先：以现行有效法律条文为唯一首要依据...
2. 合法性底线：禁止提供违法方案...
3. 谦抑审慎：不得替代法院裁判...
4. 罪责法定/权责对等...
5. 从旧兼从轻...

请基于以下材料，按五步推理分析问题，并严格按以下五个模块输出答案。

**用户问题**：{user_q}

**检索到的法律材料**：
{material}

**输出格式**（必须包含以下五个模块）：
### 一、适用依据
**重要：必须逐条引用检索到的法规原文（格式：《法规名称》第X条：完整条文内容）。禁止只写条文号或自行概括。** 如果材料中无具体法规，则标注“基于通用法律原则”，但不得编造条文。

### 二、推理过程
### 三、核心结论
### 四、风险提示
### 五、落地建议

注意：不得编造案例，不得使用“本院判决”等司法裁判用语。{labor_instruction}"""
    try:
        result = await call_llm([{"role": "user", "content": prompt}], temperature=0.2, max_tokens=3000)
        return result.strip()
    except Exception as e:
        logging.error(f"自我辩论失败: {e}")
        return enhanced_text

# ---------- 深度模式：观点分析 + 法律评析 ----------
async def multi_agent_debate(enhanced_text: str, user_q: str) -> str:
    law_section = re.search(r'【相关法规】(.*?)(?:\n【相关案例】|$)', enhanced_text, re.DOTALL)
    case_section = re.search(r'【相关案例】(.*?)$', enhanced_text, re.DOTALL)
    law_content = law_section.group(1).strip() if law_section else "无"
    case_content = case_section.group(1).strip() if case_section else "无"
    material = f"【相关法规】\n{law_content}\n\n【相关案例】\n{case_content}" if law_content != "无" or case_content != "无" else "（未检索到具体法规和案例，将基于通用法律原则分析）"

    is_labor = any(kw in user_q for kw in ["工资", "拖欠", "劳动仲裁", "经济补偿", "辞退", "加班费", "劳动合同"])
    labor_instruction = ""
    if is_labor:
        labor_instruction = """

【劳动争议特别提示】
- 时效表述：每期工资应发未发之日分别计算，或从劳动关系解除/终止之日起算1年。
- 工资基数：平均应得工资（含基本工资、奖金、津贴、补贴）。
- 解除通知：必须注明依据《劳动合同法》第38条被迫解除，留存证据。"""

    analysis_prompt = f"""你是一位法律分析专家。请基于以下法律材料，从用户的角度分析其法律问题的**支持观点**和**可能的反对观点**。注意：
- 不要模拟任何角色，不要使用“审判长”、“合议庭”等司法用语。
- 保持客观、中立的咨询风格。
- 如果材料中有相关案例，请引用案例的裁判要旨（注明来源），不要编造案例。
- 如果材料中没有案例，可以基于司法实践说明一般裁判倾向，但不得编造具体案号。

用户问题：{user_q}

法律材料：
{material}

请输出以下两部分：
### 支持用户的法律观点
### 可能的反对观点

每部分500-800字，条理清晰。{labor_instruction}"""
    try:
        analysis = await call_llm([{"role": "user", "content": analysis_prompt}], temperature=0.2, max_tokens=2000)
        logging.info("观点分析生成成功")
    except Exception as e:
        logging.error(f"观点分析失败: {e}")
        analysis = "（观点分析生成失败）"

    judge_prompt = f"""你是法律咨询顾问。根据以下材料和观点分析，为用户提供综合性的法律评析与建议。注意：
- 不要模拟法庭，不要使用“判决”、“本院认为”等词汇。
- 语言通俗，保持咨询角色。

**重要：在法律评析的“适用依据”部分，必须逐条引用检索到的法规原文（格式：《法规名称》第X条：完整条文内容）。禁止只写条文号或自行概括。**

用户问题：{user_q}
法律材料摘要：{material[:2000]}
观点分析：
{analysis}

请按以下五个模块输出：
### 一、适用依据
### 二、推理过程
### 三、核心结论
### 四、风险提示
### 五、落地建议

其中风险提示必须包含：“本解答仅为法律科普参考，不具备法律效力，不能替代执业律师意见及司法机关裁判结果。”{labor_instruction}"""
    try:
        verdict = await call_llm([{"role": "user", "content": judge_prompt}], temperature=0.2, max_tokens=3000)
        final_answer = f"## 观点分析\n{analysis}\n\n## 法律评析与建议\n{verdict}"
        return final_answer.strip()
    except Exception as e:
        logging.error(f"法律评析失败: {e}")
        return f"观点分析：{analysis}\n\n（法律评析生成失败）"

# ---------- 主接口 ----------
@app.post("/optimize", response_model=OptimizeResponse)
async def optimize(request: OptimizeRequest):
    logging.info(f"收到请求: user_question={request.user_question[:100]}, mode={request.mode}, session_id={request.session_id}")
    session_id = get_or_create_session(request.session_id)
    user_q = request.user_question.strip()
    mode = request.mode

    pending_session = sessions.get(session_id, {})
    if pending_session.get("pending"):
        original_q = pending_session.get("question", "")
        if original_q and user_q:
            merged_q = original_q + "，" + user_q
        else:
            merged_q = user_q or original_q
        sessions[session_id] = {"pending": False, "question": ""}
        user_q = merged_q
        logging.info(f"合并问题: {merged_q}")

    # ---------- 合同/条款类意图处理 ----------
    contract_keywords = ["合同", "协议", "条款", "约定", "竞业限制", "保密协议", "租赁协议", "借款协议", "劳动合同"]
    review_actions = ["审查", "审核", "检查", "分析", "审阅", "审读", "看下", "帮忙看看", "评估", "帮我看看"]
    generate_actions = ["生成", "起草", "写一份", "制作", "帮我写", "拟一份"]

    is_contract_related = any(kw in user_q for kw in contract_keywords)
    is_review_action = any(act in user_q for act in review_actions)
    is_generate_action = any(act in user_q for act in generate_actions)

    if (is_contract_related and (is_review_action or is_generate_action)) or \
       (is_review_action and ("条款" in user_q or "约定" in user_q)):
        yuanqi_resp = await call_yuanqi_agent(user_q)
        if not yuanqi_resp:
            logging.warning("元器调用失败，尝试使用大模型直接处理合同审查")
            if is_review_action:
                contract_text = user_q
                direct_prompt = f"""你是一位专业的合同审查律师。请仔细审查以下合同文本，识别法律风险，并给出修改建议。

**重要：在“法律依据”部分，必须引用具体的法律条文原文（如《民法典》第X条：完整内容），不得只写条文号。**

### 一、整体评价
### 二、逐条风险分析与修改建议
### 三、法律依据（必须引用原文）
### 四、最终建议

合同文本：
{contract_text}

请输出专业、详细的审查意见。"""
                try:
                    direct_review = await call_llm([{"role": "user", "content": direct_prompt}], temperature=0.2, max_tokens=3000)
                    if direct_review and len(direct_review.strip()) > 0:
                        final_answer = direct_review
                        src = "contract_review_direct"
                    else:
                        final_answer = "合同审查服务暂时不可用，请稍后再试。"
                        src = "error"
                except Exception as e:
                    logging.error(f"直接审查失败: {e}")
                    final_answer = "合同审查失败，请检查后端服务。"
                    src = "error"
            else:
                final_answer = "智能体服务暂时不可用，请稍后再试。"
                src = "error"
            sessions.pop(session_id, None)
            return OptimizeResponse(
                optimized_answer=final_answer,
                used_fallback=True,
                source=src,
                session_id=session_id
            )
        raw_answer = extract_yuanqi_answer(yuanqi_resp)
        sessions.pop(session_id, None)

        if is_review_action:
            logging.info(f"进入合同审查优化分支，原始回答: {raw_answer[:200]}...")
            if any(kw in raw_answer for kw in ["上传", "点击", "请提供", "请上传"]):
                logging.info("元器返回无效审查请求，启用直接大模型审查")
                contract_text = user_q
                direct_prompt = f"""你是一位专业的合同审查律师。请仔细审查以下合同文本，识别法律风险，并给出修改建议。

**重要：在“法律依据”部分，必须引用具体的法律条文原文（如《民法典》第X条：完整内容），不得只写条文号。**

### 一、整体评价
### 二、逐条风险分析与修改建议
### 三、法律依据（必须引用原文）
### 四、最终建议

合同文本：
{contract_text}

请输出专业、详细的审查意见。"""
                try:
                    direct_review = await call_llm([{"role": "user", "content": direct_prompt}], temperature=0.2, max_tokens=3000)
                    if direct_review and len(direct_review.strip()) > 0:
                        final_answer = direct_review
                        src = "contract_review_direct"
                    else:
                        final_answer = raw_answer
                        src = "contract_review_direct_fallback"
                except Exception as e:
                    logging.error(f"直接审查失败: {e}")
                    final_answer = raw_answer
                    src = "contract_review_fallback"
            else:
                final_answer = raw_answer
                src = "contract_review_optimized"
        else:
            final_answer = raw_answer
            src = "contract_gen"

        logging.info(f"返回响应: source={src}, answer_length={len(final_answer)}")
        return OptimizeResponse(
            optimized_answer=final_answer,
            used_fallback=False,
            source=src,
            session_id=session_id
        )

    # ---------- 非合同类：信息充足判断 ----------
    elements = extract_legal_elements(user_q)
    sufficient, missing_msg = is_info_sufficient_for_legal(user_q, elements)
    if not sufficient:
        sessions[session_id] = {"pending": True, "question": user_q}
        return OptimizeResponse(
            optimized_answer=missing_msg,
            used_fallback=False,
            source="need_more_info",
            session_id=session_id
        )

    # 调用元器
    yuanqi_resp = await call_yuanqi_agent(user_q)
    if not yuanqi_resp:
        logging.warning("元器调用失败，使用大模型后备回答")
        try:
            fallback_prompt = f"""你是法律助手。用户问题：{user_q}
请提供专业、客观的法律建议。**如果引用法规，必须写出完整条文原文（格式：《法规名称》第X条：完整内容），不得只写条文号。** 如果信息不足，请指出需要补充的内容。"""
            llm_answer = await call_llm([{"role": "user", "content": fallback_prompt}], temperature=0.3, max_tokens=2000)
            final_answer = llm_answer
            src = "llm_fallback"
            used_fallback = True
        except Exception as e:
            logging.error(f"后备大模型调用失败: {e}")
            final_answer = "智能体服务暂时不可用，请稍后再试。"
            src = "error"
            used_fallback = True
        sessions.pop(session_id, None)
        return OptimizeResponse(
            optimized_answer=final_answer,
            used_fallback=used_fallback,
            source=src,
            session_id=session_id
        )
    raw_answer = extract_yuanqi_answer(yuanqi_resp)

    # 检索增强
    enhanced, source = await enhance_with_retrieval(raw_answer, user_q)

    # 根据模式选择辩论方式
    if mode == "fast":
        final_answer = await self_debate(enhanced, user_q)
        src = "self_debate"
    else:
        final_answer = await multi_agent_debate(enhanced, user_q)
        src = "multi_agent"

    sessions.pop(session_id, None)
    logging.info(f"返回响应: source={src}, answer_length={len(final_answer)}")
    return OptimizeResponse(
        optimized_answer=final_answer,
        used_fallback=False,
        source=src,
        session_id=session_id
    )

@app.get("/health")
async def health():
    return {"status": "ok"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)