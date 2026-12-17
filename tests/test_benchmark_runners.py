from __future__ import annotations

import json
from collections.abc import Mapping
from pathlib import Path

import pytest

from pricing_agent.benchmark_llm import parse_json_object
from pricing_agent.browsecomp_evaluation import BrowseCompInput
from pricing_agent.browsecomp_runner import LLMBrowseCompAgent, SQLiteFTSCorpus
from pricing_agent.finfact_evaluation import EvidenceSnippet, FinFactInput
from pricing_agent.finfact_runner import LLMFinFactVerifier, MajorityVerifier


class FixedModel:
    def __init__(self, reply: Mapping[str, object]) -> None:
        self.reply = reply
        self.seen: list[tuple[str, str]] = []

    def ask(self, system: str, user: str) -> Mapping[str, object]:
        self.seen.append((system, user))
        return self.reply


class SequenceModel:
    def __init__(self, replies: list[Mapping[str, object]]) -> None:
        self.replies = iter(replies)

    def ask(self, system: str, user: str) -> Mapping[str, object]:
        return next(self.replies)


def test_json_parser_uses_the_last_complete_object() -> None:
    assert parse_json_object('draft {"label":"false"}\n```json\n{"label":"true"}\n```') == {"label": "true"}


def test_finfact_runner_exposes_only_claim_and_evidence() -> None:
    model = FixedModel({"label": "nei"})
    verifier = LLMFinFactVerifier(model)
    decision = verifier.verify(
        FinFactInput(
            "case-1",
            "Revenue doubled.",
            (EvidenceSnippet("Revenue was unchanged.", ("https://source.test",)),),
        )
    )

    assert decision.label == "NEI"
    assert "Revenue doubled." in model.seen[0][1]
    assert "Revenue was unchanged." in model.seen[0][1]
    assert "https://source.test" not in model.seen[0][1]


def _revenue_case() -> FinFactInput:
    return FinFactInput(
        "case-2",
        "Revenue doubled in 2020.",
        (EvidenceSnippet("The company's revenue doubled in 2020, its annual report says.", ()),),
    )


def test_finfact_runner_keeps_a_label_whose_quote_is_in_the_evidence() -> None:
    model = FixedModel({"quote": "The company's revenue doubled in 2020", "label": "true"})

    assert LLMFinFactVerifier(model).verify(_revenue_case()).label == "true"


@pytest.mark.parametrize(
    "reply",
    [
        {"label": "true"},
        {"quote": "", "label": "false"},
        {"quote": "Revenue tripled in 2020 according to analysts", "label": "true"},
        {"quote": "revenue doubled", "label": "true"},
    ],
    ids=["no quote", "empty quote", "quote not in evidence", "quote too short"],
)
def test_finfact_runner_turns_an_unsupported_true_or_false_into_nei(reply: Mapping[str, object]) -> None:
    assert LLMFinFactVerifier(FixedModel(reply)).verify(_revenue_case()).label == "NEI"


def test_quote_match_ignores_case_and_punctuation() -> None:
    from pricing_agent.finfact_runner import quote_in_evidence

    assert quote_in_evidence(
        "THE COMPANY'S REVENUE -- doubled in 2020!", "- The company's revenue doubled in 2020."
    )


@pytest.mark.parametrize("variant", ["relaxed", "factcheck", "factcheck-examples"])
def test_loose_variants_keep_a_label_backed_by_any_retyped_quote(variant: str) -> None:
    model = FixedModel(
        {
            "quotes": ["unrelated words here and there", "the companys revenue doubled in 2020 annual"],
            "label": "true",
        }
    )

    assert LLMFinFactVerifier(model, variant).verify(_revenue_case()).label == "true"
    assert model.seen[0][0].startswith("You")


@pytest.mark.parametrize(
    "reply",
    [
        {"label": "false"},
        {"quotes": [], "label": "true"},
        {"quotes": "not a list", "label": "true"},
        {"quotes": ["Revenue fell sharply across every region that year"], "label": "false"},
    ],
    ids=["no quotes", "empty list", "not a list", "quote not in evidence"],
)
def test_loose_variants_turn_an_unbacked_label_into_nei(reply: Mapping[str, object]) -> None:
    assert LLMFinFactVerifier(FixedModel(reply), "relaxed").verify(_revenue_case()).label == "NEI"


def test_loose_quote_match_needs_most_words_in_one_sentence() -> None:
    from pricing_agent.finfact_runner import quote_matches

    sentences = ["The company's revenue doubled in 2020, its annual report says.", "Costs fell."]
    assert quote_matches("company's revenue doubled in 2020 report", sentences)
    assert not quote_matches("revenue doubled while costs fell in 2020", sentences)
    assert not quote_matches("revenue doubled", sentences)


def test_finfact_cli_refuses_a_manifest_above_its_call_budget(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from scripts import run_finfact_evaluation

    references = [
        {
            "claim": "Revenue rose.",
            "label": "true",
            "url": "https://one.test",
            "evidence": [{"sentence": "Revenue rose.", "hrefs": []}],
            "image_data": [],
        }
    ]
    reference_path = tmp_path / "references.json"
    reference_path.write_text(json.dumps(references), encoding="utf-8")
    case = run_finfact_evaluation.load_references(reference_path)[0]
    manifest = tmp_path / "manifest.json"
    manifest.write_text(json.dumps({"cases": [{"case_id": case.id}]}), encoding="utf-8")
    monkeypatch.setattr(run_finfact_evaluation, "llm_chain_from_env", lambda _: pytest.fail("called"))

    with pytest.raises(SystemExit):
        run_finfact_evaluation.main(
            [str(reference_path), str(manifest), str(tmp_path / "out.json"), "--max-calls", "0"]
        )


def test_browsecomp_runner_searches_the_fixed_index_then_cites_a_retrieved_document(
    tmp_path: Path,
) -> None:
    from scripts.prepare_browsecomp_corpus import build

    source = tmp_path / "corpus.jsonl"
    source.write_text(
        "\n".join(
            [
                json.dumps({"docid": "d1", "text": "Paris is in France.", "url": None}),
                json.dumps({"docid": "d2", "text": "Tokyo is in Japan.", "url": None}),
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    database = tmp_path / "corpus.sqlite"
    assert build(source, database, "fixture-v1") == 2
    corpus = SQLiteFTSCorpus(database)
    try:
        model = SequenceModel(
            [
                {"action": "search", "query": "Paris France"},
                {"action": "answer", "answer": "France", "citations": ["d1"]},
            ]
        )
        decision = LLMBrowseCompAgent(model, max_turns=2).answer(
            BrowseCompInput("q1", "Which country contains Paris?"), corpus
        )
    finally:
        corpus.close()

    assert decision.answer == "France"
    assert decision.retrieved_docids[0] == "d1"
    assert decision.cited_docids == ("d1",)


def test_browsecomp_final_turn_cannot_start_another_search(tmp_path: Path) -> None:
    from scripts.prepare_browsecomp_corpus import build

    source = tmp_path / "corpus.jsonl"
    source.write_text(
        json.dumps({"docid": "d1", "text": "Some evidence", "url": None}) + "\n",
        encoding="utf-8",
    )
    database = tmp_path / "corpus.sqlite"
    build(source, database, "fixture-v1")
    corpus = SQLiteFTSCorpus(database)
    try:
        decision = LLMBrowseCompAgent(
            SequenceModel([{"action": "search", "query": "more"}]), max_turns=1
        ).answer(BrowseCompInput("q1", "Question"), corpus)
    finally:
        corpus.close()

    assert decision.answer.startswith("Unable to determine")
    assert decision.retrieved_docids == ()


def test_finfact_cli_default_budget_leaves_room_for_fallback_attempts(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from scripts import run_finfact_evaluation

    references = [
        {
            "claim": f"Revenue rose {n}.",
            "label": "true",
            "url": f"https://{n}.test",
            "evidence": [{"sentence": "Revenue rose.", "hrefs": []}],
            "image_data": [],
        }
        for n in range(8)
    ]
    reference_path = tmp_path / "references.json"
    reference_path.write_text(json.dumps(references), encoding="utf-8")
    cases = run_finfact_evaluation.load_references(reference_path)
    manifest = tmp_path / "manifest.json"
    manifest.write_text(json.dumps({"cases": [{"case_id": c.id} for c in cases]}), encoding="utf-8")
    budgets: list[int] = []

    class Model:
        requests = 0
        models_used: list[str] = []

        def __init__(self, providers: object, max_requests: int, temperature: float = 0.0) -> None:
            budgets.append(max_requests)

        def ask(self, system: str, user: str) -> dict[str, str]:
            return {"label": "true"}

    monkeypatch.setattr(run_finfact_evaluation, "llm_chain_from_env", lambda _: ["provider"])
    monkeypatch.setattr(run_finfact_evaluation, "HostedJSONModel", Model)

    run_finfact_evaluation.main([str(reference_path), str(manifest), str(tmp_path / "out.json")])

    assert budgets == [8 + 3]


def _finfact_inputs(tmp_path: Path, count: int) -> tuple[Path, Path, list[str]]:
    from scripts import run_finfact_evaluation

    references = [
        {
            "claim": f"Revenue rose {n}.",
            "label": "true",
            "url": f"https://{n}.test",
            "evidence": [{"sentence": "Revenue rose.", "hrefs": []}],
            "image_data": [],
        }
        for n in range(count)
    ]
    reference_path = tmp_path / "references.json"
    reference_path.write_text(json.dumps(references), encoding="utf-8")
    ids = [c.id for c in run_finfact_evaluation.load_references(reference_path)]
    manifest = tmp_path / "manifest.json"
    manifest.write_text(json.dumps({"cases": [{"case_id": i} for i in ids]}), encoding="utf-8")
    return reference_path, manifest, ids


def test_finfact_cli_keeps_each_answer_and_resumes_after_a_stop(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from scripts import run_finfact_evaluation

    from pricing_agent.finfact_evaluation import load_predictions

    reference_path, manifest, ids = _finfact_inputs(tmp_path, 5)
    output = tmp_path / "out.json"
    asked: list[str] = []
    budgets: list[int] = []
    stop_after: list[int] = [2]

    class Model:
        requests = 0
        models_used: list[str] = []

        def __init__(self, providers: object, max_requests: int, temperature: float = 0.0) -> None:
            budgets.append(max_requests)

        def ask(self, system: str, user: str) -> dict[str, str]:
            if stop_after and len(asked) == stop_after[0]:
                raise RuntimeError("model request budget was exhausted")
            asked.append(user)
            return {"label": "false"}

    monkeypatch.setattr(run_finfact_evaluation, "llm_chain_from_env", lambda _: ["provider"])
    monkeypatch.setattr(run_finfact_evaluation, "HostedJSONModel", Model)

    with pytest.raises(RuntimeError, match="exhausted"):
        run_finfact_evaluation.main([str(reference_path), str(manifest), str(output)])
    partial = output.with_suffix(".json.partial.jsonl")
    assert len(partial.read_text(encoding="utf-8").splitlines()) == 2
    assert not output.exists()

    stop_after.clear()
    asked.clear()
    run_finfact_evaluation.main([str(reference_path), str(manifest), str(output)])

    assert len(asked) == 3  # only the cases without a saved answer are asked again
    assert budgets == [5 + 3, 3 + 3]  # the second budget covers only what is left
    assert [p.case_id for p in load_predictions(output)] == ids
    meta = json.loads(output.with_suffix(".json.meta.json").read_text(encoding="utf-8"))
    assert meta["resumed_from_saved_progress"] == 2
    assert meta["text_case_count"] == 5


@pytest.mark.parametrize(
    ("labels", "expected"),
    [
        (["true", "true", "false"], "true"),
        (["false", "nei", "false"], "false"),
        (["true", "false", "nei"], "NEI"),
    ],
)
def test_majority_keeps_the_label_most_samples_agree_on(labels: list[str], expected: str) -> None:
    quote = "The company's revenue doubled in 2020"
    model = SequenceModel([{"quote": quote, "label": label} for label in labels])

    assert MajorityVerifier(LLMFinFactVerifier(model), 3).verify(_revenue_case()).label == expected
