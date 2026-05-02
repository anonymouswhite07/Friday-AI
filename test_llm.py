from openai import OpenAI
import os
from dotenv import load_dotenv

load_dotenv()

client = OpenAI(
  base_url = "https://integrate.api.nvidia.com/v1",
  api_key = os.getenv("LLM_KEY", "")
)

completion = client.chat.completions.create(
  model="openai/gpt-oss-120b",
  messages=[{"role":"user","content":"Hello, this is a test! Are you the gpt-oss-120b model? Please provide a short answer."}],
  temperature=1,
  top_p=1,
  max_tokens=256,
  stream=True
)

for chunk in completion:
  if not getattr(chunk, "choices", None):
    continue
  reasoning = getattr(chunk.choices[0].delta, "reasoning_content", None)
  if reasoning:
    print(reasoning, end="", flush=True)
  if chunk.choices and getattr(chunk.choices[0].delta, "content", None) is not None:
    print(chunk.choices[0].delta.content, end="", flush=True)

print("\n")
