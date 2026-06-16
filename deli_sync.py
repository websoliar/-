# deli_sync.py
import requests
import logging
from typing import List, Dict, Optional

def call_deli_api_sync(keywords_list: List[str]) -> Optional[Dict]:
    url = "https://openapi.delilegal.com/api/qa/v3/search/queryListLaw"
    headers = {
        "Content-Type": "application/json",
        "appid": "QthdBErlyaYvyXul",
        "secret": "EC5D455E6BD348CE8E18BE05926D2EBE"
    }
    payload = {
        "pageNo": 1,
        "pageSize": 10,
        "sortField": "correlation",
        "sortOrder": "desc",
        "condition": {
            "keywords": keywords_list,
            "fieldName": "semantic"
        }
    }
    logging.info(f"得理API请求: {payload}")
    try:
        response = requests.post(url, headers=headers, json=payload, timeout=10)
        logging.info(f"状态码: {response.status_code}")
        response_text = response.text
        logging.info(f"原始响应: {response_text[:1000]}")
        response.raise_for_status()
        data = response.json()
        if data.get("success"):
            body = data.get("body", {})
            inner_body = body.get("body", {})
            law_list = inner_body.get("data", [])
            if law_list:
                regulations = [{"title": item.get("title", ""), "content": item.get("content", "")[:300]} for item in law_list]
                logging.info(f"✅ 法规API返回 {len(regulations)} 条法规")
                return {"regulations": regulations, "cases": []}
            else:
                logging.warning("⚠️ 法规API返回成功但无数据")
        else:
            logging.warning(f"⚠️ 法规API返回失败: {data.get('msg')}")
        return None
    except Exception as e:
        logging.error(f"❌ 法规API调用异常: {e}")
        return None