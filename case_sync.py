# case_sync.py
import requests
import logging
from typing import List, Dict

def call_case_api_sync(keywords_list: List[str]) -> List[Dict]:
    url = "https://openapi.delilegal.com/api/qa/v3/search/queryListCase"
    headers = {
        "Content-Type": "application/json",
        "appid": "QthdBErlyaYvyXul",
        "secret": "EC5D455E6BD348CE8E18BE05926D2EBE"
    }
    keyword_str = " ".join(keywords_list)
    payload = {
        "pageNo": 1,
        "pageSize": 10,
        "sortField": "correlation",
        "sortOrder": "desc",
        "condition": {
            "keyword": keyword_str
        }
    }
    logging.info(f"案例API请求: {payload}")
    try:
        response = requests.post(url, headers=headers, json=payload, timeout=10)
        logging.info(f"案例API状态码: {response.status_code}")
        response_text = response.text
        logging.info(f"案例API原始响应(前1000字符): {response_text[:1000]}")
        response.raise_for_status()
        data = response.json()
        if data.get("success"):
            # 修正：案例数据在 body.data 中
            body = data.get("body", {})
            case_list = body.get("data", [])
            if case_list:
                logging.info(f"✅ 案例API返回 {len(case_list)} 条案例")
                return case_list
            else:
                logging.warning("⚠️ 案例API返回成功但无数据")
        else:
            logging.warning(f"⚠️ 案例API返回失败: {data.get('msg')}")
        return []
    except Exception as e:
        logging.error(f"❌ 案例API调用异常: {e}")
        return []