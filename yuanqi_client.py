# yuanqi_client.py
import httpx
import asyncio
import logging
from typing import Optional, Dict, Any

YUANQI_API_URL = "https://yuanqi.tencent.com/openapi/v1/agent/chat/completions"
ASSISTANT_ID = "2040615814852545728"
APPKEY = "mXkVmGgBriM7vrRieJ387Y1OfWpuQGIp"

async def call_yuanqi_agent(user_question: str, retries: int = 4) -> Optional[Dict[str, Any]]:
    headers = {
        "Authorization": f"Bearer {APPKEY}",
        "X-Source": "openapi",
        "Content-Type": "application/json",
    }
    payload = {
        "assistant_id": ASSISTANT_ID,
        "user_id": "xiaolv_user",
        "stream": False,
        "messages": [
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": user_question}
                ]
            }
        ]
    }
    logging.info(f"元器API请求: {payload}")
    for attempt in range(retries + 1):
        try:
            async with httpx.AsyncClient(timeout=120.0) as client:  # 增加到120秒
                resp = await client.post(YUANQI_API_URL, json=payload, headers=headers)
                logging.info(f"元器API状态码: {resp.status_code}")
                if resp.status_code == 200:
                    return resp.json()
                else:
                    logging.error(f"元器API错误 (尝试 {attempt+1}/{retries+1}): status={resp.status_code}, body={resp.text}")
                    if attempt < retries:
                        await asyncio.sleep(2 ** attempt)  # 指数退避
                        continue
                    return None
        except httpx.TimeoutException:
            logging.error(f"元器API超时 (尝试 {attempt+1}/{retries+1})")
            if attempt < retries:
                await asyncio.sleep(2 ** attempt)
                continue
            return None
        except Exception as e:
            logging.error(f"元器API异常 (尝试 {attempt+1}/{retries+1}): {e}")
            if attempt < retries:
                await asyncio.sleep(2 ** attempt)
                continue
            return None
    return None

def extract_yuanqi_answer(api_response: Dict[str, Any]) -> str:
    try:
        return api_response['choices'][0]['message']['content']
    except (KeyError, IndexError):
        logging.error("解析元器响应失败")
        return ""