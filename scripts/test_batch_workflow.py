#!/usr/bin/env python3
from __future__ import annotations

import argparse
import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import batch_workflow
from test_export_latex_project import make_archive
from test_paper_preflight import add_readiness_inputs, write_ready_report


def write_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


class BatchWorkflowTests(unittest.TestCase):
    def make_batch(self, root: Path) -> Path:
        (root / "paper-list.pdf").write_bytes(b"%PDF paper list")
        source = root / "source.pdf"
        source.write_bytes(b"%PDF source")
        work = root / "work"
        work.mkdir()
        ledger = {
            "schema_version": 1,
            "batch_id": "classic-protocols",
            "source_list": {
                "path": "paper-list.pdf",
                "section": "Classic protocols",
            },
            "zotero_target": {"id": "C1", "name": "Unread papers"},
            "output_root": "output/pdf",
            "papers": [
                {
                    "order": 1,
                    "slug": "01-paper",
                    "title": "A Paper",
                    "year": "2020",
                    "identity": {"doi": "10.1000/example"},
                    "source_pdf": "source.pdf",
                    "work_dir": "work",
                    "final_dir": "translations/papers/group/01-paper",
                    "stage": "queued",
                }
            ],
        }
        path = root / "batch-run.json"
        write_json(path, ledger)
        return path

    def make_validated_artifacts(self, root: Path) -> None:
        source = root / "source.pdf"
        work = root / "work"
        source_hash = sha256(source)
        write_json(
            work / "manifest.json",
            {
                "source_sha256": source_hash,
                "boundary": {"needs_boundary_review": False},
                "source_review": {
                    "status": "pass",
                    "applied_operations": 0,
                },
                "visual_inventory": {"status": "pass"},
            },
        )
        (work / "translation-units.jsonl").write_text(
            '{"id":"u1","translatable":true}\n',
            encoding="utf-8",
        )
        (work / "translations.jsonl").write_text(
            '{"id":"u1","translated_text":"译文"}\n',
            encoding="utf-8",
        )
        (work / "中文翻译.pdf").write_bytes(b"%PDF translated")
        make_archive(work / "LaTeX源码包.zip", source, work / "中文翻译.pdf")
        write_json(
            work / "zotero-item.json",
            {"title": "A Paper", "date": "2020", "DOI": "10.1000/example"},
        )
        write_json(work / "中文翻译.layout.json", {"layout": "ok"})
        write_json(
            work / "translated-preview" / "validation-report.json",
            {
                "status": "pass",
                "metrics": {
                    "strict_invariants": True,
                    "invariant_text_misses": 0,
                    "translated_pages": 1,
                },
            },
        )
        write_json(
            work / "quick-validation.json",
            {"status": "pass", "metrics": {"source_sha256": source_hash,
             "pdf_sha256": sha256(work / "中文翻译.pdf"), "pages": 1}},
        )
        write_json(
            work / "source-review-report.json",
            {"status": "pass", "applied_operations": 0},
        )
        write_json(work / "visual-review.json", {
            "schema_version": 1, "status": "pass", "page_count": 1, "source_sha256": source_hash,
            "translated_sha256": sha256(work / "中文翻译.pdf"),
            "reviewer": {"role": "visual-review", "agent_id": "test-reviewer", "mode": "subagent"},
            "contact_sheet_reviewed": True, "open_issues": [],
            "pages": [{"page": 1, "status": "pass", "image": "page-0001.png",
                       "checks": ["Margins and text legible."], "findings": []}],
        })
        add_readiness_inputs(work / "manifest.json")

    def test_prepared_stage_requires_current_passing_preflight(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self.make_batch(root)
            self.make_validated_artifacts(root)
            work = root / "work"
            source_hash = sha256(root / "source.pdf")
            self.assertTrue(batch_workflow._manifest_prepared(work, source_hash))
            report = work / "paper-preflight.json"
            report.unlink()
            self.assertFalse(batch_workflow._manifest_prepared(work, source_hash))
            write_ready_report(work / "manifest.json")
            payload = json.loads(report.read_text(encoding="utf-8"))
            payload["status"] = "fail"
            write_json(report, payload)
            self.assertFalse(batch_workflow._manifest_prepared(work, source_hash))
            write_ready_report(work / "manifest.json")
            units = work / "translation-units.jsonl"
            units.write_text(units.read_text(encoding="utf-8") + "\n", encoding="utf-8")
            self.assertFalse(batch_workflow._manifest_prepared(work, source_hash))

    def test_visual_review_is_required_and_bound_to_packaged_pdf(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            ledger_path = self.make_batch(root)
            self.make_validated_artifacts(root)
            review = root / "work" / "visual-review.json"
            valid = review.read_bytes()
            review.unlink()
            args = argparse.Namespace(ledger=ledger_path, slug="01-paper")
            with self.assertRaises(batch_workflow.BatchWorkflowError):
                batch_workflow.cmd_package(args)
            review.write_bytes(valid)
            with mock.patch("builtins.print"):
                batch_workflow.cmd_package(args)
            ledger, path = batch_workflow.load_ledger(ledger_path)
            paths = batch_workflow._paper_paths(ledger, path, ledger["papers"][0])
            final_pdf = paths["final_dir"] / "中文翻译.pdf"
            accepted_bytes = final_pdf.read_bytes()
            paths["translated_pdf"].write_bytes(b"unreviewed staging revision")
            with self.assertRaises(batch_workflow.BatchWorkflowError):
                batch_workflow.cmd_package(args)
            self.assertEqual(final_pdf.read_bytes(), accepted_bytes)
            (paths["final_dir"] / "中文翻译.pdf").write_bytes(b"changed after review")
            self.assertFalse(batch_workflow._final_bundle_complete(paths))

    def test_next_resumes_first_nonterminal_paper(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            ledger_path = self.make_batch(root)
            args = argparse.Namespace(ledger=ledger_path)
            with mock.patch("builtins.print") as output:
                result = batch_workflow.cmd_next(args)
            saved, _ = batch_workflow.load_ledger(ledger_path)
        self.assertEqual(result, 0)
        self.assertEqual(saved["papers"][0]["stage"], "queued")
        payload = json.loads(output.call_args.args[0])
        self.assertEqual(payload["paper"]["slug"], "01-paper")

    def test_package_uses_configurable_final_directory(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            ledger_path = self.make_batch(root)
            self.make_validated_artifacts(root)
            args = argparse.Namespace(ledger=ledger_path, slug="01-paper")
            with mock.patch("builtins.print"):
                result = batch_workflow.cmd_package(args)
            ledger, _ = batch_workflow.load_ledger(ledger_path)
            final_dir = root / "translations" / "papers" / "group" / "01-paper"
            final_names = sorted(path.name for path in final_dir.iterdir())
        self.assertEqual(result, 0)
        self.assertEqual(ledger["papers"][0]["stage"], "packaged")
        self.assertEqual(
            final_names,
            sorted(
                name
                for key, name in batch_workflow.FINAL_NAMES.items()
                if key != "source_review_report"
            ),
        )

    def test_package_never_creates_original_markdown_or_summary(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            ledger_path = self.make_batch(root)
            self.make_validated_artifacts(root)
            work = root / "work"
            (work / "中文翻译正文.md").write_text("old translation", encoding="utf-8")
            (work / "中文论文总结.md").write_text("old summary", encoding="utf-8")
            write_json(work / "summary-validation.json", {"status": "fail"})
            with mock.patch("builtins.print"):
                batch_workflow.cmd_package(argparse.Namespace(ledger=ledger_path, slug="01-paper"))
            ledger, path = batch_workflow.load_ledger(ledger_path)
            paths = batch_workflow._paper_paths(ledger, path, ledger["papers"][0])
            self.assertTrue(batch_workflow._final_bundle_complete(paths))
            for filename in ("原文 PDF.pdf", "中文翻译正文.md", "中文论文总结.md", "summary-validation.json"):
                self.assertFalse((paths["final_dir"] / filename).exists())
            self.assertEqual((root / "source.pdf").read_bytes(), b"%PDF source")

    def test_source_review_report_remains_required_after_work_manifest_removal(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            ledger_path = self.make_batch(root)
            ledger, path = batch_workflow.load_ledger(ledger_path)
            ledger["zotero_enabled"] = False
            write_json(ledger_path, ledger)
            self.make_validated_artifacts(root)
            paths = batch_workflow._paper_paths(ledger, path, ledger["papers"][0])
            manifest_path = paths["work_dir"] / "manifest.json"
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            manifest["source_review"]["applied_operations"] = 1
            write_json(manifest_path, manifest)
            review_path = paths["source_review_report"]
            review = json.loads(review_path.read_text(encoding="utf-8"))
            review["applied_operations"] = 1
            write_json(review_path, review)
            write_ready_report(manifest_path)

            with mock.patch("builtins.print"):
                batch_workflow.cmd_package(argparse.Namespace(ledger=ledger_path, slug="01-paper"))
            packaged, _ = batch_workflow.load_ledger(ledger_path)
            self.assertIs(packaged["papers"][0]["source_review_required"], True)

            manifest_path.unlink()
            audit_path = root / "batch-audit.json"
            args = argparse.Namespace(ledger=ledger_path, report=audit_path, zotero=False)
            final_review = paths["final_dir"] / batch_workflow.FINAL_NAMES["source_review_report"]
            self.assertTrue(final_review.is_file())
            with mock.patch("builtins.print"):
                self.assertEqual(batch_workflow.cmd_audit(args), 0)
                final_review.unlink()
                self.assertEqual(batch_workflow.cmd_audit(args), 1)
            audit = json.loads(audit_path.read_text(encoding="utf-8"))
            self.assertIs(audit["papers"][0]["final_bundle"], False)

    def test_zotero_audit_uses_packaged_identity_after_staging_metadata_removal(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            ledger_path = self.make_batch(root)
            self.make_validated_artifacts(root)
            ledger, path = batch_workflow.load_ledger(ledger_path)
            paper = ledger["papers"][0]
            paths = batch_workflow._paper_paths(ledger, path, paper)
            metadata = {"title": "Exact Paper Title", "date": "2020", "_sourceParentKey": "PARENT1"}
            write_json(paths["metadata"], metadata)
            with mock.patch("builtins.print"):
                batch_workflow.cmd_package(argparse.Namespace(ledger=ledger_path, slug="01-paper"))
            paths["metadata"].unlink()

            target = {"library_type": "user", "library_id": "0"}
            with (
                mock.patch.object(batch_workflow.zotero_ingest, "resolve_target", return_value=target),
                mock.patch.object(batch_workflow.zotero_ingest, "Client"),
                mock.patch.object(batch_workflow.zotero_ingest, "local_matches", return_value=[]) as matches,
            ):
                batch_workflow.audit_paper_zotero(ledger, path, paper)
            self.assertEqual(matches.call_args.args, (metadata,))

    def test_strict_validation_flag_is_required(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            ledger_path = self.make_batch(root)
            self.make_validated_artifacts(root)
            report = root / "work" / "translated-preview" / "validation-report.json"
            payload = json.loads(report.read_text(encoding="utf-8"))
            payload["metrics"]["strict_invariants"] = False
            write_json(report, payload)
            ledger, path = batch_workflow.load_ledger(ledger_path)
            batch_workflow.refresh_ledger(ledger, path)
        self.assertEqual(ledger["papers"][0]["stage"], "translated")

    def test_source_archive_must_match_packaged_source_and_accepted_pdf(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            ledger_path = self.make_batch(root)
            self.make_validated_artifacts(root)
            args = argparse.Namespace(ledger=ledger_path, slug="01-paper")
            archive = root / "work/LaTeX源码包.zip"
            valid = archive.read_bytes()
            archive.unlink()
            with self.assertRaises(batch_workflow.BatchWorkflowError):
                batch_workflow.cmd_package(args)
            archive.write_bytes(valid)
            with mock.patch("builtins.print"):
                batch_workflow.cmd_package(args)
            ledger, path = batch_workflow.load_ledger(ledger_path)
            paths = batch_workflow._paper_paths(ledger, path, ledger["papers"][0])
            wrong = root / "wrong.pdf"
            wrong.write_bytes(b"different accepted PDF")
            make_archive(paths["final_dir"] / "LaTeX源码包.zip", root / "source.pdf", wrong)
            self.assertFalse(batch_workflow._final_bundle_complete(paths))

    def test_source_hash_change_invalidates_only_that_paper(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            ledger_path = self.make_batch(root)
            self.make_validated_artifacts(root)
            with mock.patch("builtins.print"):
                batch_workflow.cmd_package(
                    argparse.Namespace(ledger=ledger_path, slug="01-paper")
                )
            (root / "source.pdf").write_bytes(b"%PDF changed")
            ledger, path = batch_workflow.load_ledger(ledger_path)
            batch_workflow.refresh_ledger(ledger, path)
        self.assertEqual(ledger["papers"][0]["stage"], "queued")
        self.assertIn("hash changed", ledger["papers"][0]["state_error"])

    def test_audit_zotero_marks_complete_existing_translation(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            ledger_path = self.make_batch(root)
            result = {
                "ok": True,
                "translated": True,
                "parent_key": "PARENT1",
                "verification": {
                    "ok": True,
                    "children": [
                        {"title": "中文翻译 PDF"},
                        {"title": "LaTeX 源码包"},
                    ],
                },
            }
            with (
                mock.patch.object(
                    batch_workflow,
                    "audit_paper_zotero",
                    return_value=result,
                ),
                mock.patch("builtins.print"),
            ):
                code = batch_workflow.cmd_audit_zotero(
                    argparse.Namespace(ledger=ledger_path)
                )
            ledger, _ = batch_workflow.load_ledger(ledger_path)
        self.assertEqual(code, 0)
        self.assertEqual(ledger["papers"][0]["stage"], "skipped_existing")
        self.assertEqual(ledger["papers"][0]["zotero_parent_key"], "PARENT1")

    def test_mixed_batch_checks_actual_collection_for_each_paper(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            ledger_path = self.make_batch(Path(directory))
            ledger, _ = batch_workflow.load_ledger(ledger_path)
            fallback = ledger["zotero_target"]
            topic = {"id": "user:0/collections/GRAPHICS", "name": "Graphics"}
            ledger["papers"].append({
                **ledger["papers"][0], "order": 2, "slug": "02-paper",
                "title": "Second Paper", "identity": {"doi": "10.1000/second"},
                "work_dir": "second-work", "final_dir": "second-final",
                "zotero_target": topic,
            })
            write_json(ledger_path, ledger)

            keys = {fallback["id"]: "FALLBACK", topic["id"]: "GRAPHICS"}
            parents = {
                paper["title"]: {
                    "key": f"PARENT{paper['order']}",
                    "_raw": {"library": {"type": "user"}, "data": {"collections": ["FALLBACK"]}},
                }
                for paper in ledger["papers"]
            }

            def resolve(target_id, name):
                return {"id": target_id, "name": name, "collection_key": keys[target_id],
                        "library_type": "user", "library_id": "0"}

            ingestion = batch_workflow.zotero_ingest
            with (
                mock.patch.object(ingestion, "resolve_target", side_effect=resolve) as targets,
                mock.patch.object(ingestion, "Client") as client,
                mock.patch.object(ingestion, "local_matches",
                                  side_effect=lambda metadata, **kw: [parents[metadata["title"]]]),
                mock.patch.object(ingestion, "fetch_local_children", return_value=[]),
                mock.patch.object(ingestion, "verify_generated_children",
                                  side_effect=lambda *a, **kw: {"ok": True, "errors": []}),
                mock.patch("builtins.print") as output,
            ):
                client.return_value.__enter__.return_value.server_id = "test-server"
                self.assertEqual(batch_workflow.cmd_audit_zotero(argparse.Namespace(ledger=ledger_path)), 1)
                result = json.loads(output.call_args.args[0])
                self.assertTrue(result["papers"]["01-paper"]["translated"])
                wrong_collection = result["papers"]["02-paper"]["verification"]
                self.assertFalse(wrong_collection["ok"])
                self.assertEqual(wrong_collection["target"]["id"], topic["id"])
                self.assertIn("requested library/collection", wrong_collection["errors"][-1])
                self.assertEqual(targets.call_args_list, [
                    mock.call(fallback["id"], fallback["name"]),
                    mock.call(topic["id"], topic["name"]),
                ])
                saved, _ = batch_workflow.load_ledger(ledger_path)
                self.assertEqual([p["stage"] for p in saved["papers"]], ["skipped_existing", "queued"])

                parents["Second Paper"]["_raw"]["data"]["collections"].append("GRAPHICS")
                self.assertEqual(batch_workflow.cmd_audit_zotero(argparse.Namespace(ledger=ledger_path)), 0)
            saved, _ = batch_workflow.load_ledger(ledger_path)
        self.assertEqual([p["stage"] for p in saved["papers"]], ["skipped_existing", "skipped_existing"])
        self.assertEqual(saved["papers"][1]["zotero_verification"]["target"]["id"], topic["id"])

    def test_zotero_batch_without_fallback_requires_a_target_for_each_paper(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            ledger_path = self.make_batch(Path(directory))
            ledger, _ = batch_workflow.load_ledger(ledger_path)
            ledger["papers"][0]["zotero_target"] = ledger.pop("zotero_target")
            ledger["papers"].append({
                **ledger["papers"][0], "order": 2, "slug": "02-paper",
                "title": "Second Paper",
            })
            write_json(ledger_path, ledger)
            loaded, _ = batch_workflow.load_ledger(ledger_path)
            self.assertEqual(loaded["papers"], ledger["papers"])

            del ledger["papers"][1]["zotero_target"]
            write_json(ledger_path, ledger)
            with self.assertRaisesRegex(batch_workflow.BatchWorkflowError, "02-paper: .*zotero_target"):
                batch_workflow.load_ledger(ledger_path)

    def test_malformed_paper_target_does_not_fall_back_to_batch_target(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            ledger_path = self.make_batch(Path(directory))
            ledger, _ = batch_workflow.load_ledger(ledger_path)
            for invalid in (None, [], {}, {"id": "C2"}, {"id": 2, "name": "Graphics"},
                            {"id": "C2", "name": " "}, {"id": " ", "name": "Graphics"}):
                with self.subTest(invalid=invalid):
                    ledger["papers"][0]["zotero_target"] = invalid
                    write_json(ledger_path, ledger)
                    with self.assertRaisesRegex(batch_workflow.BatchWorkflowError, "01-paper: paper zotero_target"):
                        batch_workflow.load_ledger(ledger_path)

    def test_record_zotero_requires_live_pdf_and_latex_verification(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            ledger_path = self.make_batch(root)
            self.make_validated_artifacts(root)
            with mock.patch("builtins.print"):
                batch_workflow.cmd_package(
                    argparse.Namespace(ledger=ledger_path, slug="01-paper")
                )
            result = {
                "ok": True,
                "translated": True,
                "parent_key": "PARENT1",
                "verification": {"ok": True, "children": [{}, {}]},
            }
            with (
                mock.patch.object(
                    batch_workflow,
                    "audit_paper_zotero",
                    return_value=result,
                ),
                mock.patch("builtins.print"),
            ):
                code = batch_workflow.cmd_record_zotero(
                    argparse.Namespace(
                        ledger=ledger_path,
                        slug="01-paper",
                        parent_key="PARENT1",
                    )
                )
            ledger, _ = batch_workflow.load_ledger(ledger_path)
        self.assertEqual(code, 0)
        self.assertEqual(ledger["papers"][0]["stage"], "zotero_verified")

    def test_local_only_batch_treats_packaged_as_terminal(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            ledger_path = self.make_batch(root)
            payload = json.loads(ledger_path.read_text(encoding="utf-8"))
            payload["zotero_enabled"] = False
            payload.pop("zotero_target")
            write_json(ledger_path, payload)
            self.make_validated_artifacts(root)
            with mock.patch("builtins.print"):
                batch_workflow.cmd_package(
                    argparse.Namespace(ledger=ledger_path, slug="01-paper")
                )
            with mock.patch("builtins.print") as output:
                batch_workflow.cmd_next(argparse.Namespace(ledger=ledger_path))
            result = json.loads(output.call_args.args[0])
        self.assertTrue(result["complete"])

    def test_invalid_stage_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            ledger_path = self.make_batch(root)
            payload = json.loads(ledger_path.read_text(encoding="utf-8"))
            payload["papers"][0]["stage"] = "published"
            write_json(ledger_path, payload)
            with self.assertRaises(batch_workflow.BatchWorkflowError):
                batch_workflow.load_ledger(ledger_path)


if __name__ == "__main__":
    unittest.main()
