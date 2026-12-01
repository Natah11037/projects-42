from pathlib import Path
import ast
from src.models import MinimalSource


class Chunker:
    def __init__(self, max_chunk_size: int = 2000):
        self.max_chunk_size = max_chunk_size

    def index(self, data_dir: str = "data/raw"):
        files = []
        data_path = Path(data_dir)
        for path in data_path.rglob("*"):
            if path.is_file() and path.suffix in [".txt", ".md", ".py"]:
                files.append(path)
        return files

    def chunk_text(self):
        chunked_text = []
        files = self.index()
        for file in files:
            if file.suffix in [".txt", ".md"]:
                with open(file, "r") as f:
                    text = f.read()
                i = 0
                while i < len(text):
                    if len(text) <= self.max_chunk_size:
                        chunked_text.append(MinimalSource(
                            file_path=file.as_posix(),
                            first_character_index=i,
                            last_character_index=len(text)
                        ))
                        break
                    if i + self.max_chunk_size <= len(text):
                        end = i + self.max_chunk_size
                    else:
                        end = len(text)
                    dot = text.rfind(".", i, end)
                    newline = text.rfind("\n", i, end)

                    if dot == -1 and newline == -1:
                        space = text.rfind(" ", i, end)
                        if space == -1:

                            
                            cut = end - 1
                        else:
                            cut = space
                    else:
                        cut = max(dot, newline)
                    cut += 1
                    chunked_text.append(MinimalSource(
                        file_path=file.as_posix(),
                        first_character_index=i,
                        last_character_index=cut
                        ))
                    i = cut
        return chunked_text

    def chunk_python(self):
        chunked_code = []
        files = self.index()
        for file in files:
            if file.suffix == ".py":
                with open(file, "r") as f:
                    code = f.read()
                tree = ast.parse(code)
                stack = []
                cut_text_stack = []
                cut_text_len = 0
                len_glb = 0
                i = 0
                while i < len(tree.body):
                    element = tree.body[i]
                    stack.append(element)
                    for text in stack:
                        len_glb += len(str(text))
                    if (len_glb > self.max_chunk_size) and (len(stack) == 1):
                        for cut_text in text.body:
                            cut_text_stack.append(cut_text)
                            for stacked_cut_text in cut_text_stack:
                                cut_text_len += len(str(stacked_cut_text))
                            if (cut_text_len <= self.max_chunk_size) and (
                                    len(cut_text_stack) == 1):
                                
                            elif (cut_text_len > self.max_chunk_size) and (
                                    len(cut_text_stack) > 1):
                                chunked_code.append(MinimalSource(
                                    file_path=file.as_posix(),
                                    first_character_index=cut_text.lineno - 1,
                                    last_character_index=cut_text.end_lineno
                                ))
                                cut_text_stack = []
                                cut_text_len = 0

                    elif (len_glb > self.max_chunk_size) and (len(stack) > 1):
                        stack.pop()
                        chunked_code.append(MinimalSource(
                            file_path=file.as_posix(),
                            first_character_index=element.lineno - 1,
                            last_character_index=element.end_lineno
                        ))
                        stack = []
                        len_glb = 0
                    i += 1
        return chunked_code
