import ast
from src.models import MinimalSource


class Chunker:
    """Splits corpus files into chunks."""

    def chunk_text(file: str, max_chunk_size: int) -> list[MinimalSource]:
        """Split text and Markdown files into chunks."""
        chunked_text = []
        chunked_text_text = []
        with open(file, "r") as f:
            text = f.read()
        i = 0
        while i < len(text):
            if i + max_chunk_size >= len(text):
                chunked_text.append(MinimalSource(
                    file_path=file.as_posix(),
                    first_character_index=i,
                    last_character_index=len(text)
                ))
                chunked_text_text.append(text[i:len(text)])
                break
            end = i + max_chunk_size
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
            chunked_text_text.append(text[i:cut + 1])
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
        return chunked_text, chunked_text_text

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
    def __emit_stack(stack, chunked_code, file, line_lengths):
        if not stack:
            return
        first_character_index = sum(line_lengths[line_number]for line_number
                                    in range(1, stack[0].lineno))
        last_character_index = sum(line_lengths[line_number]for line_number
                                   in range(1, stack[-1].end_lineno))
        chunked_code.append(MinimalSource(
            file_path=file.as_posix(),
            first_character_index=first_character_index,
            last_character_index=last_character_index,
        ))

    def chunk_python(file: str, max_chunk_size: int):
        """Split Python files into chunks."""
        chunked_code = []
        chunked_code_text = []
        with open(file, "r") as f:
            code = f.read()
        tree = ast.parse(code)
        stack = []
        len_glb = 0
        lines = code.splitlines(keepends=True)
        line_lengths = {
            line_number: len(line)
            for line_number, line in enumerate(lines, start=1)
        }
        for element in tree.body:
            element_len = len(ast.get_source_segment(code, element))
            if element_len > max_chunk_size:
                Chunker.__emit_stack(stack, chunked_code, file, line_lengths)
                stack = []
                len_glb = 0
                children = Chunker.statement_children(element)
                for child in children:
                    child_len = len(ast.get_source_segment(code, child))
                    if child_len > max_chunk_size:
                        Chunker.__emit_stack(stack, chunked_code, file, line_lengths)
                        stack = []
                        len_glb = 0
                        first_character_index = sum(line_lengths[i] for i
                                                    in range(child.lineno - 1))
                        print(first_character_index)
                        chunked_code.append(MinimalSource(
                            file_path=file.as_posix(),
                            first_character_index=child.lineno - 1,
                            last_character_index=child.end_lineno,
                        ))
                        chunked_code_text.append(
                            code[child.lineno - 1:child.end_lineno])
                        continue
                    if stack and len_glb + child_len > (
                            max_chunk_size):
                        Chunker.__emit_stack(stack, chunked_code, file, line_lengths)
                        stack = []
                        len_glb = 0
                    stack.append(child)
                    len_glb += child_len
                Chunker.__emit_stack(stack, chunked_code, file, line_lengths)
                if not children:
                    chunked_code.append(MinimalSource(
                        file_path=file.as_posix(),
                        first_character_index=element.lineno - 1,
                        last_character_index=element.end_lineno,
                    ))
                    chunked_code_text.append(
                        code[element.lineno - 1:element.end_lineno])
                continue

            if stack and len_glb + element_len > max_chunk_size:
                Chunker.__emit_stack(stack, chunked_code, file, line_lengths)
                stack = []
                len_glb = 0

            stack.append(element)
            len_glb += element_len

        Chunker.__emit_stack(stack, chunked_code, file, line_lengths)
        return chunked_code, chunked_code_text
