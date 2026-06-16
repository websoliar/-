import requests
import json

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
        "keywords": ["相邻关系", "垃圾堆放"],
        "fieldName": "semantic"
    }
}
print("请求:", json.dumps(payload, ensure_ascii=False))
resp = requests.post(url, headers=headers, json=payload, timeout=10)
print("状态码:", resp.status_code)
print("响应:", resp.text)