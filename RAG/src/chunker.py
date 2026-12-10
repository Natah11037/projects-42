from pathlib import Path
import ast
from src.models import MinimalSource


class Chunker:
    """Splits corpus files into chunks."""

    def __init__(self, max_chunk_size: int = 2000):
        """Initialize the chunker with a maximum chunk size."""
        self.max_chunk_size = max_chunk_size

    def index(self, data_dir: str = "data/raw"):
        """List supported files in the data directory."""
        files = []
        data_path = Path(data_dir)
        for path in data_path.rglob("*"):
            if path.is_file() and path.suffix in [".txt", ".md", ".py"]:
                files.append(path)
        return files

    def chunk_text(self):
        """Split text and Markdown files into chunks."""
        chunked_text = []
        files = self.index()
        for file in files:
            if file.suffix in [".txt", ".md"]:
                with open(file, "r") as f:
                    text = f.read()
                i = 0
                while i < len(text):
                    if i + self.max_chunk_size >= len(text):
                        chunked_text.append(MinimalSource(
                            file_path=file.as_posix(),
                            first_character_index=i,
                            last_character_index=len(text)
                        ))
                        break
                    end = i + self.max_chunk_size
                    dot = text.rfind(".", i, end)
                    newline = text.rfind("\n", i, end)
                    if dot == -1 and newline == -1:
                        space = text.rfind(" ", i, end)
                        cut = end if space == -1 else space + 1
                    else:
                        cut = max(dot, newline) + 1
                    chunked_text.append(MinimalSource(
                        file_path=file.as_posix(),
                        first_character_index=i,
                        last_character_index=cut
                    ))
                    if cut >= len(text):
                        break
                    chunk_len = cut - i
                    if chunk_len >= 200:
                        effective_overlap = int(chunk_len * 0.15)
                    elif chunk_len < 200 and chunk_len >= 2:
                        effective_overlap = min(30, chunk_len // 2)
                    else:
                        effective_overlap = 0
                    target_i = max(i + 1, cut - effective_overlap)
                    space = text.find(" ", target_i, cut)
                    i = space + 1 if space != -1 else target_i
        return chunked_text

    @staticmethod
    def statement_children(node):
        children = []
        for child in ast.iter_child_nodes(node):
            if isinstance(child, ast.stmt):
                children.append(child)
            else:
                children.extend(Chunker.statement_children(child))

        return sorted(children, key=lambda child: (
            child.lineno, child.col_offset))

    @staticmethod
    def __emit_stack(stack, chunked_code, file):
        if not stack:
            return
        chunked_code.append(MinimalSource(
            file_path=file.as_posix(),
            first_character_index=stack[0].lineno - 1,
            last_character_index=stack[-1].end_lineno,
        ))

    def chunk_python(self):
        """Split Python files into chunks."""
        chunked_code = []
        files = self.index()
        for file in files:
            if file.suffix == ".py":
                with open(file, "r") as f:
                    code = f.read()
                tree = ast.parse(code)
                stack = []
                len_glb = 0
                for element in tree.body:
                    element_len = len(str(element))
                    if element_len > self.max_chunk_size:
                        self.__emit_stack(stack, chunked_code, file)
                        stack = []
                        len_glb = 0
                        children = self.statement_children(element)
                        for child in children:
                            child_len = len(str(child))
                            if child_len > self.max_chunk_size:
                                self.__emit_stack(stack, chunked_code, file)
                                stack = []
                                len_glb = 0
                                chunked_code.append(MinimalSource(
                                    file_path=file.as_posix(),
                                    first_character_index=child.lineno - 1,
                                    last_character_index=child.end_lineno,
                                ))
                                continue
                            if stack and len_glb + child_len > (
                                    self.max_chunk_size):
                                self.__emit_stack(stack, chunked_code, file)
                                stack = []
                                len_glb = 0
                            stack.append(child)
                            len_glb += child_len
                        self.__emit_stack(stack, chunked_code, file)
                        if not children:
                            chunked_code.append(MinimalSource(
                                file_path=file.as_posix(),
                                first_character_index=element.lineno - 1,
                                last_character_index=element.end_lineno,
                            ))
                        continue

                    if stack and len_glb + element_len > self.max_chunk_size:
                        self.__emit_stack(stack, chunked_code, file)
                        stack = []
                        len_glb = 0

                    stack.append(element)
                    len_glb += element_len

                self.__emit_stack(stack, chunked_code, file)
        return chunked_code
