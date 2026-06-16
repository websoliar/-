# retrieval.py
import asyncio
import logging
from typing import Optional, Dict, Any, List

from llm_client import call_llm
from deli_sync import call_deli_api_sync
from case_sync import call_case_api_sync

# ---------- 法规 API 调用 ----------
async def _call_law_api(keywords_list: List[str]) -> Optional[Dict]:
    if not keywords_list:
        return None
    loop = asyncio.get_running_loop()
    result = await loop.run_in_executor(None, call_deli_api_sync, keywords_list)
    return result

# ---------- 案例 API 调用 ----------
async def _call_case_api(keywords_list: List[str]) -> List[Dict]:
    if not keywords_list:
        return []
    loop = asyncio.get_running_loop()
    return await loop.run_in_executor(None, call_case_api_sync, keywords_list)

# ---------- 查询重写（规则 + 大模型）----------
REWRITE_RULES = {
    "垃圾": "相邻关系 垃圾堆放 排除妨碍",
    "拖欠工资": "劳动合同 工资拖欠 经济补偿",
    "押金": "租赁合同 押金返还",
    "噪音": "相邻关系 噪声污染",
    "漏水": "相邻关系 房屋漏水 赔偿",
    "邻居打人": "人身损害 赔偿 治安管理",
    "不交社保": "社会保险 缴纳义务 行政处罚",
}

async def rewrite_query_with_llm(original_query: str) -> str:
    for kw, replacement in REWRITE_RULES.items():
        if kw in original_query:
            logging.info(f"规则命中: {kw} -> {replacement}")
            return replacement
    prompt = f"""请将以下口语化问题重写为法律检索关键词（用空格分隔），只输出关键词，不要解释。
示例：
输入：邻居天天在我家门口扔垃圾怎么办
输出：相邻关系 垃圾堆放 排除妨碍

输入：公司拖欠我三个月工资了
输出：劳动合同 工资拖欠 经济补偿

输入：{original_query}
输出："""
    try:
        rewritten = await call_llm([{"role": "user", "content": prompt}], temperature=0.1, max_tokens=50)
        rewritten = rewritten.strip()
        if rewritten:
            logging.info(f"大模型重写: {original_query} -> {rewritten}")
            return rewritten
        else:
            fallback = original_query.replace("怎么办", "").replace("咋办", "").replace("怎么", "").strip()
            return fallback if fallback else original_query
    except Exception as e:
        logging.error(f"大模型重写失败: {e}")
        return original_query

# ---------- 统一检索函数（法规+案例）----------
async def search_law_and_case(question: str) -> Dict[str, Any]:
    # 1. 查询重写
    rewritten = await rewrite_query_with_llm(question)
    keywords = rewritten.split() if rewritten else [question]
    if not keywords:
        keywords = [question]
    logging.info(f"检索关键词列表: {keywords}")

    # 2. 并行调用法规和案例 API
    law_task = _call_law_api(keywords)
    case_task = _call_case_api(keywords)
    law_result, case_list = await asyncio.gather(law_task, case_task)

    # 3. 格式化法规
    regulations = law_result.get("regulations", []) if law_result else []

    # 4. 格式化案例
    cases = []
    for item in case_list:
        cases.append({
            "title": item.get("title", "未知名案例"),
            "content": item.get("content", "")[:300],
            "court": item.get("court", ""),
            "date": item.get("date", "")
        })
    return {"regulations": regulations, "cases": cases}

# ---------- 分级检索接口（兼容 main.py）----------
async def deli_search_l2(question: str) -> Optional[Dict]:
    return await search_law_and_case(question)

async def deli_search_l1(question: str) -> Optional[Dict]:
    return await search_law_and_case(question)

async def deli_search_l3(question: str) -> Optional[Dict]:
    return await search_law_and_case(question)

def format_retrieval_result(data: Dict) -> str:
    regs = data.get("regulations", [])
    cases = data.get("cases", [])
    output = []
    if regs:
        output.append("【相关法规】")
        for r in regs[:2]:
            output.append(f"- {r['title']}：{r['content'][:200]}...")
    if cases:
        output.append("\n【相关案例】")
        for c in cases[:2]:
            output.append(f"- {c['title']}（{c.get('court', '')} {c.get('date', '')}）：{c['content'][:100]}...")
    return "\n".join(output) if output else ""