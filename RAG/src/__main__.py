import fire
from src.rag_cli import RagCLI


if __name__ == "__main__":
    res = RagCLI()
    fire.Fire(res)
