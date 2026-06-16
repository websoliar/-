import asyncio
from llm_client import call_llm

async def test():
    result = await call_llm([{"role": "user", "content": "你好，请介绍一下自己"}], temperature=0.2)
    print(f"LLM返回: {result}")

if __name__ == "__main__":
    asyncio.run(test())