import json
from pathlib import Path
from typing import List, Tuple

import bm25s
import pytest

from src.chunker import Chunker
from src.models import AnsweredQuestion, MinimalSource, RagDataset


DATASET_PATH = Path("data/datasets/AnsweredQuestions/dataset_docs_public.json")
EXPECTED_QUESTION_COUNT = 100
RECALL_VALUES = (1, 3, 5, 10)


def compute_iou(span_a: Tuple[int, int], span_b: Tuple[int, int]) -> float:
    """Calcule l'Intersection over Union entre deux plages de caractères."""
    start_a, end_a = span_a
    start_b, end_b = span_b
    intersection = max(0, min(end_a, end_b) - max(start_a, start_b))
    union = (end_a - start_a) + (end_b - start_b) - intersection
    return intersection / union if union > 0 else 0.0


@pytest.fixture(scope="module")
def answered_questions() -> List[AnsweredQuestion]:
    dataset = RagDataset.model_validate_json(DATASET_PATH.read_text(encoding="utf-8"))
    questions = [
        question
        for question in dataset.rag_questions
        if isinstance(question, AnsweredQuestion)
    ]
    assert len(questions) == EXPECTED_QUESTION_COUNT, (
        f"Le dataset doit contenir {EXPECTED_QUESTION_COUNT} questions avec réponses, "
        f"mais en contient {len(questions)}."
    )
    return questions


@pytest.fixture(scope="module")
def document_chunks() -> List[MinimalSource]:
    return Chunker(max_chunk_size=2000).chunk_text()


def test_chunk_constraints(document_chunks: List[MinimalSource]) -> None:
    """Vérifie les limites de taille des chunks sur le corpus réel."""
    assert document_chunks, "chunk_text n'a produit aucun chunk."

    for chunk in document_chunks:
        span_len = chunk.last_character_index - chunk.first_character_index
        assert 0 < span_len <= 2000, (
            f"Chunk invalide ({span_len} caractères) dans {chunk.file_path}"
        )
        file_path = Path(chunk.file_path)
        assert file_path.is_file(), f"Fichier introuvable : {chunk.file_path}"
        text_length = len(file_path.read_text(encoding="utf-8"))
        assert 0 <= chunk.first_character_index < chunk.last_character_index <= text_length


def test_bm25s_recall_on_100_dataset_questions(
    answered_questions: List[AnsweredQuestion],
    document_chunks: List[MinimalSource],
) -> None:
    """Affiche Recall@1/3/5/10 pour les 100 questions documentées du dataset."""
    chunk_texts = [
        Path(chunk.file_path).read_text(encoding="utf-8")[
            chunk.first_character_index:chunk.last_character_index
        ]
        for chunk in document_chunks
    ]

    corpus_tokens = bm25s.tokenize(chunk_texts, stopwords="en", show_progress=False)
    retriever = bm25s.BM25()
    retriever.index(corpus_tokens, show_progress=False)

    hits_by_k = {k: 0 for k in RECALL_VALUES}

    for question in answered_questions:
        query_tokens = bm25s.tokenize(
            question.question, stopwords="en", show_progress=False
        )
        results, _scores = retriever.retrieve(
            query_tokens,
            k=min(max(RECALL_VALUES), len(document_chunks)),
            show_progress=False,
        )
        retrieved_chunks = [document_chunks[int(index)] for index in results[0]]

        for k in RECALL_VALUES:
            if any(
                Path(chunk.file_path) == Path(source.file_path)
                and compute_iou(
                    (chunk.first_character_index, chunk.last_character_index),
                    (source.first_character_index, source.last_character_index),
                )
                >= 0.05
                for chunk in retrieved_chunks[:k]
                for source in question.sources
            ):
                hits_by_k[k] += 1

    recalls = {
        k: hits / len(answered_questions)
        for k, hits in hits_by_k.items()
    }
    print(
        f"Questions évaluées : {len(answered_questions)}\n"
        + " ".join(
            f"Recall@{k}: {recalls[k]:.1%} ({hits_by_k[k]}/{len(answered_questions)})"
            for k in RECALL_VALUES
        )
    )
