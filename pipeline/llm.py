from langchain_core.messages import HumanMessage, SystemMessage
from langchain_ollama import ChatOllama, OllamaEmbeddings

MODEL = "qwen3:8b"
EMBED_MODEL = "nomic-embed-text"  # small model that turns text into vectors
MAX_PROMPT_CHARS = 12_000  # refuse very long prompts

# temperature=0: the same question gives the same answer.
# num_predict=1024: the answer is at most 1,024 tokens.
# reasoning=False: qwen3 "thinks" (hidden reasoning) before answering by default; turning that
# off made a log review about 10x faster (334 s -> 32 s on CPU) with the same answer.
llm = ChatOllama(model=MODEL, temperature=0, num_predict=1024, reasoning=False)
embedder = OllamaEmbeddings(model=EMBED_MODEL)


def ask_llm(system: str, prompt: str) -> str:
    ##Send instructions (system) and a question (prompt) to qwen3:8b. Return its answer.
    if len(system) + len(prompt) > MAX_PROMPT_CHARS:
        raise ValueError(f"Prompt is over {MAX_PROMPT_CHARS} characters; make it shorter.")

    messages = [SystemMessage(content=system), HumanMessage(content=prompt)]
    response = llm.invoke(messages)
    return response.text


def embed(texts: list[str]) -> list[list[float]]:
    ###Turn each text into a vector (a list of numbers). Similar meaning -> similar vectors.
    return embedder.embed_documents(texts)


if __name__ == "__main__":
    answer = ask_llm(
        system="You are a concise assistant.",
        prompt="In one sentence: what is ai?",
    )
    print(answer)
