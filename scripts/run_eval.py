"""Evaluate the local LLM lead classifier against the labelled eval dataset."""

import asyncio
import json
from pathlib import Path

from foclyra_agent.config import get_settings
from foclyra_agent.llm.ollama import OllamaLLMClient
from foclyra_agent.models import SearchResult


async def main() -> None:
    settings = get_settings()
    dataset_path = Path("evals/dataset.json")
    samples = json.loads(dataset_path.read_text(encoding="utf-8"))

    llm = OllamaLLMClient(
        base_url=settings.ollama_base_url,
        classifier_model=settings.classifier_model,
        drafting_model=settings.drafting_model,
    )

    correct = 0
    for idx, sample in enumerate(samples, start=1):
        result = SearchResult(
            url=f"https://www.linkedin.com/posts/eval-{idx}",
            canonical_url=f"https://www.linkedin.com/posts/eval-{idx}",
            title=sample["title"],
            snippet=sample["snippet"],
        )
        analysis = await llm.analyze_post(result)
        expected = sample["expected_relevance"]
        matched = analysis.relevance.value == expected
        correct += int(matched)
        status = "PASS" if matched else "FAIL"
        print(
            f"[{status}] #{idx}: expected={expected:<6} got={analysis.relevance.value:<6} "
            f"(score={analysis.score}) | {sample['title']}"
        )

    accuracy = (correct / len(samples)) * 100 if samples else 0.0
    print(f"\nAccuracy: {correct}/{len(samples)} ({accuracy:.1f}%)")


if __name__ == "__main__":
    asyncio.run(main())
