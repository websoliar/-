import os
from openai import AsyncOpenAI
from tenacity import retry, stop_after_attempt, wait_exponential
from dotenv import load_dotenv

load_dotenv()

ARK_API_KEY = os.getenv("ARK_API_KEY")
MODEL_ID = os.getenv("MODEL_ID")
BASE_URL = "https://ark.cn-beijing.volces.com/api/v3"

if not ARK_API_KEY:
    raise ValueError("请设置环境变量 ARK_API_KEY")
if not MODEL_ID:
    raise ValueError("请设置环境变量 MODEL_ID")

client = AsyncOpenAI(
    base_url=BASE_URL,
    api_key=ARK_API_KEY,
)

@retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=2, max=10))
async def call_llm(messages: list, temperature: float = 0.2, max_tokens: int = 2000) -> str:
    """调用豆包大模型（Responses API）"""
    response = await client.responses.create(
        model=MODEL_ID,
        input=messages,
        temperature=temperature,
        max_output_tokens=max_tokens,
    )
    return response.output_text

if __name__ == "__main__":
    import asyncio
    async def test():
        result = await call_llm([{"role": "user", "content": "你好，请用一句话介绍自己"}])
        print(result)
    asyncio.run(test())