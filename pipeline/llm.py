from langchain_core.messages import HumanMessage, SystemMessage
from langchain_ollama import ChatOllama

MODEL = "qwen3:8b"
MAX_PROMPT_CHARS = 12_000  # refuse very long prompts

# temperature=0: the same question gives the same answer.
# num_predict=1024: the answer is at most 1,024 tokens.
llm = ChatOllama(model=MODEL, temperature=0, num_predict=1024)


def ask_llm(system: str, prompt: str) -> str:
    ##Send instructions (system) and a question (prompt) to qwen3:8b. Return its answer.
    if len(system) + len(prompt) > MAX_PROMPT_CHARS:
        raise ValueError(f"Prompt is over {MAX_PROMPT_CHARS} characters; make it shorter.")

    messages = [SystemMessage(content=system), HumanMessage(content=prompt)]
    response = llm.invoke(messages)
    return response.text


if __name__ == "__main__":
    answer = ask_llm(
        system="You are a concise assistant.",
        prompt="In one sentence: what is ai?",
    )
    print(answer)
