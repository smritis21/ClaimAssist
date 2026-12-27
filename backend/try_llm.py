from app.llm.client import LLMClient

client = LLMClient()
result = client.complete_json(
    system_prompt="You extract information. Reply only in JSON with keys 'city' and 'country'.",
    user_prompt="I live in The Hague and study at Leiden University.",
)
print(result)