from pathlib import Path
import json
import bm25s
from .chunker import Chunker
from .models import MinimalSource
import tqdm
import time

class RagCLI:
    def __init__(self):
        self.__chunker = Chunker
        self.__bm25s = bm25s.BM25()

    def index(self, max_chunk_size: int = 2000):
        """List supported files in the data directory."""
        if max_chunk_size <= 0 and max_chunk_size > 2000:
            raise ValueError("Value error detected, max chunk size is"
                             " not valid. Max chunk size value must be under"
                             " 2000 and higher than 0")
        chunks = []
        text_chunks = []
        data_path = Path("data/raw")
        files = [file for file in data_path.rglob("*")
                 if file.is_file() and file.suffix in [".txt", ".md", ".py"]]
        for path in tqdm.tqdm(files, desc="Chunking files ... ",
                              unit="File"):
            if path.is_file() and path.suffix in [".txt", ".md"]:
                chunk, t_chunk = self.__chunker.chunk_text(path,
                                                           max_chunk_size)
            else:
                chunk, t_chunk = self.__chunker.chunk_python(path,
                                                             max_chunk_size)
            chunks.extend(chunk)
            text_chunks.extend(t_chunk)
        self.__save(chunks, text_chunks)
        return f"{len(chunks)} chunks created."

    def __save(self, chunks: list[MinimalSource], text_chunks: list[str]):
        file = Path("data/processed/index.json")
        file.parent.mkdir(parents=True, exist_ok=True)
        with open(file, "w") as f:
            json.dump([chunk.model_dump(mode="json") for chunk in chunks],
                      f, indent=4)
        token_chunks = bm25s.tokenize(text_chunks, return_ids=False)
        token_chunks = [token_chunk for token_chunk 
                        in token_chunks if token_chunk != []]
        self.__bm25s.index(token_chunks)
        self.__bm25s.save("data/processed/bm25s", token_chunks)

    # def search()
