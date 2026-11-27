import io
import json
import os
import urllib.error
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from django.core.cache import cache
from django.core.management import call_command
from django.db import IntegrityError, transaction
from django.test import TestCase

from faq.models import FAQ
from faq.services.cache import (
    _with_ttl_jitter,
    get_active_faqs_cached,
    get_cache_version,
    invalidate_faq_cache,
)
from faq.services.llm import (
    _clean_model_output,
    _redact_secret,
    _request_json,
    detect_provider,
    generate_rag_answer,
)
from faq.services.rag import retrieve_faqs


class SeedAndRagTests(TestCase):
    def setUp(self):
        invalidate_faq_cache()
        call_command("seed_faqs")

    def test_seed_faqs_idempotent_and_kaggle_entries(self):
        first_count = FAQ.objects.filter(is_active=True).count()
        self.assertEqual(first_count, 98)

        # Pastikan mojibake UTF-8 (â€™) dari dataset mentah sudah dibersihkan saat preprocessing
        sample = FAQ.objects.get(question_en="What does it mean to have a mental illness?")
        self.assertNotIn("â€™", sample.answer)
        self.assertIn("person's", sample.answer)
        self.assertIn("mental", sample.question.lower())

        call_command("seed_faqs")
        second_count = FAQ.objects.filter(is_active=True).count()
        self.assertEqual(first_count, second_count)

    def test_retrieve_faqs_matches_bilingual_queries(self):
        en_hits = retrieve_faqs("What's the difference between CBT and DBT?")
        self.assertTrue(len(en_hits) >= 1)
        self.assertEqual(en_hits[0]["category"], "Terapi, Obat & Layanan")

        id_hits = retrieve_faqs("Apa perbedaan kecemasan dan stres?")
        self.assertTrue(len(id_hits) >= 1)
        self.assertIn("anxiety", id_hits[0]["question_en"].lower())
        self.assertEqual(id_hits[0]["category"], "Konsep Dasar & Gejala")

        substance_hits = retrieve_faqs("Bagaimana status legal minyak CBD?")
        self.assertTrue(len(substance_hits) >= 1)
        self.assertEqual(substance_hits[0]["category"], "Zat Adiktif & Gaya Hidup")

    def test_retrieve_faqs_matches_mental_health_crisis_and_depression(self):
        suicide_hits = retrieve_faqs("Bagaimana cara menangani pikiran bunuh diri?")
        self.assertTrue(len(suicide_hits) >= 1)
        self.assertEqual(suicide_hits[0]["category"], "Dukungan Diri & Krisis")
        self.assertIn("suicide", suicide_hits[0]["question_en"].lower())

        depression_hits = retrieve_faqs("Apa beda kesedihan biasa dengan depresi?")
        self.assertTrue(len(depression_hits) >= 1)
        self.assertIn("sadness", depression_hits[0]["question_en"].lower())

        psychiatrist_hits = retrieve_faqs("Apa perbedaan antara psikiater dan psikolog?")
        self.assertTrue(any("psychiatrist and a registered psychologist" in h["question_en"].lower() for h in psychiatrist_hits))

    def test_retrieve_faqs_rejects_unrelated_or_empty_query(self):
        self.assertEqual(retrieve_faqs(""), [])
        self.assertEqual(retrieve_faqs("???"), [])
        self.assertEqual(retrieve_faqs("resep nasi goreng spesial pedas"), [])
        self.assertEqual(retrieve_faqs("harga tiket pesawat jakarta bali besok"), [])

    def test_hybrid_bm25_outperforms_tfidf_and_ml_classifier_eval(self):
        from faq.services.classifier import get_classifier_evaluation, predict_query_category
        from faq.services.evaluation import run_rag_evaluation

        report = run_rag_evaluation()
        comp_map = {item["key"]: item for item in report["method_comparison"]}
        self.assertEqual(comp_map["hybrid"]["top1_accuracy_pct"], 100.0)
        self.assertGreaterEqual(
            comp_map["hybrid"]["top1_accuracy_pct"], comp_map["tfidf"]["top1_accuracy_pct"]
        )

        ml_eval = get_classifier_evaluation()
        self.assertEqual(ml_eval["train_count"] + ml_eval["test_count"], 98)
        self.assertGreaterEqual(ml_eval["accuracy_pct"], 70.0)

        pred_cat, pred_conf = predict_query_category("apa perbedaan cemas dan stres?")
        self.assertEqual(pred_cat, "Konsep Dasar & Gejala")
        self.assertGreater(pred_conf, 0.0)

        crisis_hits = retrieve_faqs("Bagaimana cara menangani pikiran bunuh diri?")
        crisis_res = generate_rag_answer(
            "Bagaimana cara menangani pikiran bunuh diri?", crisis_hits, api_key=""
        )
        self.assertTrue(crisis_res["is_crisis"])
        self.assertIn("excerpt", crisis_res["sources"][0])
        self.assertIn("bm25_score", crisis_res["sources"][0])

    def test_cache_aside_and_explicit_invalidation_on_faq_mutation(self):
        initial_list = get_active_faqs_cached()
        initial_ver = get_cache_version()
        self.assertEqual(len(initial_list), 98)

        new_faq = FAQ.objects.create(
            category="dukungan",
            question="How can university students manage exam burnout?",
            keywords="burnout, kelelahan akademik, stres ujian",
            answer="Take structured breaks, maintain sleep routines, and talk to campus counselors.",
            source="Kaggle Extension Test",
            is_active=True,
        )
        self.assertGreater(get_cache_version(), initial_ver)
        self.assertEqual(len(get_active_faqs_cached()), 99)

        hits = retrieve_faqs("how to manage exam burnout")
        self.assertTrue(any(h["id"] == new_faq.id for h in hits))

        new_faq.is_active = False
        new_faq.save()
        self.assertEqual(len(get_active_faqs_cached()), 98)

    def test_db_check_constraints_reject_invalid_category_or_empty_text(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                FAQ.objects.create(
                    category="tidak_valid",
                    question="Pertanyaan uji kategori salah?",
                    answer="Jawaban uji.",
                )

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                FAQ.objects.create(
                    category="dasar",
                    question="",
                    answer="Jawaban tanpa pertanyaan.",
                )

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                FAQ.objects.create(
                    category="dasar",
                    question="Pertanyaan tanpa jawaban?",
                    answer="",
                )


class LlmServiceTests(TestCase):
    def setUp(self):
        invalidate_faq_cache()

    def test_no_context_returns_honest_refusal(self):
        result = generate_rag_answer("resep bakso", retrieved_faqs=[])
        self.assertEqual(result["mode"], "no_context")
        self.assertEqual(result["sources"], [])
        self.assertFalse(result["cached"])

    def test_missing_api_key_uses_fallback_faq(self):
        faqs = [
            {
                "id": 1,
                "category": "Terapi, Obat & Layanan",
                "question": "What's the difference between CBT and DBT?",
                "answer": "CBT berfokus pada pola pikir dan perilaku, sedangkan DBT menambah regulasi emosi.",
                "source": "Kaggle Mental Health FAQ (#1706961)",
                "score": 0.45,
            }
        ]
        result = generate_rag_answer("apa perbedaan CBT dan DBT?", faqs, api_key="")
        self.assertEqual(result["mode"], "fallback_faq")
        self.assertIn("regulasi emosi", result["reply"])
        self.assertFalse(result["cached"])

    def test_mock_gemini_client_returns_rag_llm_and_caches_canonical_query(self):
        faqs = [
            {
                "id": 1,
                "category": "Terapi, Obat & Layanan",
                "question": "What's the difference between CBT and DBT?",
                "answer": "CBT focuses on thoughts while DBT emphasizes mindfulness and distress tolerance.",
                "source": "Kaggle Mental Health FAQ (#1706961)",
                "score": 0.45,
            }
        ]

        class CountingModels:
            def __init__(self):
                self.calls = 0

            def generate_content(self, model, contents, config):
                self.calls += 1
                return SimpleNamespace(
                    text="CBT berfokus pada pola pikir dan DBT menekankan toleransi stres (Sumber: #1706961)."
                )

        counting_models = CountingModels()
        fake_client = SimpleNamespace(models=counting_models)

        first = generate_rag_answer(
            "Apa perbedaan CBT dan DBT?",
            faqs,
            api_key="dummy-key",
            client_factory=lambda _key: fake_client,
        )
        self.assertEqual(first["mode"], "rag_llm")
        self.assertEqual(first["model"], "gemini-2.5-flash")
        self.assertFalse(first["cached"])
        self.assertEqual(counting_models.calls, 1)

        second = generate_rag_answer(
            "apa   perbedaan CBT dan DBT??",
            faqs,
            api_key="dummy-key",
            client_factory=lambda _key: fake_client,
        )
        self.assertTrue(second["cached"])
        self.assertEqual(counting_models.calls, 1)

    def test_detect_provider_from_key_prefixes(self):
        self.assertEqual(detect_provider("AIzaSyDemoKey123456"), "gemini")
        self.assertEqual(detect_provider("sk-proj-DemoOpenAIKey"), "openai")
        self.assertEqual(detect_provider("sk-DemoOpenAIKey"), "openai")
        self.assertEqual(detect_provider("gsk_DemoGroqKey12345"), "groq")
        self.assertEqual(detect_provider("sk-ant-DemoClaudeKey"), "anthropic")
        self.assertEqual(detect_provider("sk-or-v1-DemoOpenRouter"), "openrouter")
        self.assertEqual(detect_provider("sk-0123456789abcdef0123456789abcdef"), "deepseek")
        self.assertEqual(detect_provider("sk-DeepSeekKey", explicit_provider="deepseek"), "deepseek")
        # Prefix guard harus selalu mencegah salah pilih dropdown
        self.assertEqual(detect_provider("gsk_DemoGroqKey12345", explicit_provider="openai"), "groq")
        self.assertEqual(detect_provider("AIzaSyDemoKey123456", explicit_provider="groq"), "gemini")

    def test_secret_redaction_never_leaks_api_key(self):
        secret = "sk-proj-VerySecretToken123456"
        raw_error = f"Auth failed with token {secret} and AIzaSyAnotherSecretKey99"
        cleaned = _redact_secret(raw_error, secret)
        self.assertNotIn(secret, cleaned)
        self.assertNotIn("AIzaSyAnotherSecretKey99", cleaned)
        self.assertIn("[REDACTED_KEY]", cleaned)

    def test_multi_provider_openai_and_anthropic_adapters(self):
        faqs = [
            {
                "id": 1,
                "category": "Magang / PKL",
                "question": "Apa syarat magang?",
                "answer": "Lulus SKS minimal.",
                "source": "Pedoman Magang",
                "score": 0.45,
            }
        ]

        class FakeHttpResponse:
            def __init__(self, body: dict):
                self._payload = json.dumps(body).encode("utf-8")

            def read(self):
                return self._payload

            def __enter__(self):
                return self

            def __exit__(self, *_args):
                return False

        def fake_openai_opener(req, timeout=15):
            self.assertEqual(req.full_url, "https://api.openai.com/v1/chat/completions")
            return FakeHttpResponse({"choices": [{"message": {"content": "Jawaban OpenAI RAG."}}]})

        openai_res = generate_rag_answer(
            "syarat magang openai",
            faqs,
            api_key="sk-proj-TestOpenAIKey12345",
            http_opener=fake_openai_opener,
        )
        self.assertEqual(openai_res["mode"], "rag_llm")
        self.assertEqual(openai_res["provider"], "openai")
        self.assertEqual(openai_res["model"], "gpt-4o-mini")

        def fake_anthropic_opener(req, timeout=15):
            self.assertEqual(req.full_url, "https://api.anthropic.com/v1/messages")
            return FakeHttpResponse({"content": [{"type": "text", "text": "Jawaban Claude RAG."}]})

        claude_res = generate_rag_answer(
            "syarat magang claude",
            faqs,
            api_key="sk-ant-TestClaudeKey12345",
            http_opener=fake_anthropic_opener,
        )
        self.assertEqual(claude_res["mode"], "rag_llm")
        self.assertEqual(claude_res["provider"], "anthropic")
        self.assertEqual(claude_res["model"], "claude-sonnet-4-20250514")

    def test_groq_404_triggers_dynamic_model_discovery_and_strips_think(self):
        faqs = [
            {
                "id": 1,
                "category": "Profil & Akademik Prodi TI",
                "question": "Apa saja mata kuliah?",
                "answer": "Algoritma, Basis Data, Sistem Cerdas.",
                "source": "Kurikulum Prodi TI PNM",
                "score": 0.52,
            }
        ]

        class FakeHttpResponse:
            def __init__(self, body: dict):
                self._payload = json.dumps(body).encode("utf-8")

            def read(self):
                return self._payload

            def __enter__(self):
                return self

            def __exit__(self, *_args):
                return False

        def fake_groq_opener(req, timeout=15):
            if req.full_url == "https://api.groq.com/openai/v1/models":
                return FakeHttpResponse(
                    {
                        "data": [
                            {"id": "whisper-large-v3"},
                            {"id": "groq-live-fallback-model"},
                        ]
                    }
                )
            body = json.loads(req.data.decode("utf-8"))
            if body["model"] != "groq-live-fallback-model":
                raise urllib.error.HTTPError(
                    req.full_url,
                    404,
                    "Not Found",
                    hdrs=None,
                    fp=io.BytesIO(b'{"error": {"message": "The model does not exist"}}'),
                )
            return FakeHttpResponse(
                {
                    "choices": [
                        {
                            "message": {
                                "content": "<think>penalaran internal</think>Mata kuliah meliputi Sistem Cerdas (Sumber: Kurikulum Prodi TI PNM)."
                            }
                        }
                    ]
                }
            )

        res = generate_rag_answer(
            "matkul apa aja di prodi TI",
            faqs,
            api_key="gsk_TestGroqDiscovery123456",
            http_opener=fake_groq_opener,
        )
        self.assertEqual(res["mode"], "rag_llm")
        self.assertEqual(res["provider"], "groq")
        self.assertEqual(res["model"], "groq-live-fallback-model")
        self.assertNotIn("<think>", res["reply"])
        self.assertIn("Sistem Cerdas", res["reply"])

    def test_openrouter_402_falls_through_to_free_router(self):
        faqs = [
            {
                "id": 1,
                "category": "Magang / PKL",
                "question": "Apa syarat magang?",
                "answer": "Lulus SKS minimal.",
                "source": "Pedoman Magang",
                "score": 0.45,
            }
        ]

        class FakeHttpResponse:
            def __init__(self, body: dict):
                self._payload = json.dumps(body).encode("utf-8")

            def read(self):
                return self._payload

            def __enter__(self):
                return self

            def __exit__(self, *_args):
                return False

        def fake_openrouter_opener(req, timeout=15):
            body = json.loads(req.data.decode("utf-8"))
            if body["model"] != "openrouter/free":
                raise urllib.error.HTTPError(
                    req.full_url,
                    402,
                    "Payment Required",
                    hdrs=None,
                    fp=io.BytesIO(b'{"error": {"message": "Insufficient credits"}}'),
                )
            return FakeHttpResponse(
                {"choices": [{"message": {"content": "Jawaban via OpenRouter Free."}}]}
            )

        res = generate_rag_answer(
            "syarat magang free openrouter",
            faqs,
            api_key="sk-or-v1-TestFreeTier123456",
            http_opener=fake_openrouter_opener,
        )
        self.assertEqual(res["mode"], "rag_llm")
        self.assertEqual(res["provider"], "openrouter")
        self.assertEqual(res["model"], "openrouter/free")


class ChatViewsTests(TestCase):
    def setUp(self):
        invalidate_faq_cache()
        call_command("seed_faqs")

    def test_chat_page_and_faq_list_api(self):
        res = self.client.get("/")
        self.assertEqual(res.status_code, 200)
        self.assertContains(res, "Asisten Kesehatan Mental")
        self.assertIn("csrftoken", res.cookies)

        state_res = self.client.get("/api/chat/state/")
        self.assertEqual(state_res.status_code, 200)
        self.assertIn("csrftoken", state_res.cookies)
        state_data = state_res.json()
        self.assertEqual(state_data["faq_count"], 98)
        self.assertEqual(state_data["history"], [])
        self.assertTrue(len(state_data["quick_prompts"]) >= 1)

        api_res = self.client.get("/api/faqs/")
        self.assertEqual(api_res.status_code, 200)
        self.assertEqual(api_res.json()["count"], 98)

        eval_res = self.client.get("/api/evaluation/")
        self.assertEqual(eval_res.status_code, 200)
        eval_data = eval_res.json()
        self.assertEqual(eval_data["dataset"]["total_faqs"], 98)
        self.assertEqual(eval_data["metrics"]["top1_accuracy_pct"], 100.0)
        self.assertEqual(eval_data["metrics"]["recall_at_3_pct"], 100.0)
        self.assertEqual(eval_data["metrics"]["ood_rejection_pct"], 100.0)
        self.assertEqual(len(eval_data["method_comparison"]), 3)
        self.assertIn("accuracy_pct", eval_data["ml_classifier"])
        self.assertTrue(len(eval_data["cases"]) >= 18)

    def test_chat_api_validation_and_session_flow(self):
        bad_res = self.client.post(
            "/api/chat/",
            data=json.dumps({"message": "   "}),
            content_type="application/json",
        )
        self.assertEqual(bad_res.status_code, 400)

        with patch("faq.views.generate_rag_answer") as mocked_llm:
            mocked_llm.return_value = {
                "reply": "Syarat magang mengikuti SKS minimal.",
                "mode": "rag_llm",
                "model": "gemini-3-flash-preview",
                "sources": [{"source": "Pedoman Magang", "score": 0.41}],
                "cached": False,
            }
            ok_res = self.client.post(
                "/api/chat/",
                data=json.dumps({"message": "syarat magang"}),
                content_type="application/json",
            )
        self.assertEqual(ok_res.status_code, 200)
        self.assertEqual(ok_res.json()["mode"], "rag_llm")
        self.assertEqual(len(self.client.session["chat_history"]), 2)

        reset_res = self.client.post("/api/chat/reset/")
        self.assertEqual(reset_res.status_code, 200)
        self.assertEqual(self.client.session["chat_history"], [])

    def test_chat_api_accepts_ephemeral_header_key_without_storing_in_session(self):
        secret_key = "gsk_EphemeralLecturerKey998877"
        with patch("faq.views.generate_rag_answer") as mocked_llm:
            mocked_llm.return_value = {
                "reply": "Syarat magang minimal lulus semester 5.",
                "mode": "rag_llm",
                "model": "llama-3.3-70b-versatile",
                "provider": "groq",
                "sources": [{"source": "Pedoman Magang", "score": 0.41}],
                "cached": False,
            }
            res = self.client.post(
                "/api/chat/",
                data=json.dumps({"message": "syarat magang"}),
                content_type="application/json",
                HTTP_X_LLM_API_KEY=secret_key,
                HTTP_X_LLM_PROVIDER="auto",
            )

        self.assertEqual(res.status_code, 200)
        self.assertIn("no-store", res["Cache-Control"])
        mocked_llm.assert_called_once()
        call_kwargs = mocked_llm.call_args.kwargs
        self.assertEqual(call_kwargs["api_key"], secret_key)
        self.assertEqual(call_kwargs["provider"], "auto")

        session_dump = json.dumps(dict(self.client.session))
        self.assertNotIn(secret_key, session_dump)
        self.assertNotIn(secret_key, res.content.decode("utf-8"))

    def test_chat_api_rejects_invalid_provider_or_malformed_key(self):
        bad_provider = self.client.post(
            "/api/chat/",
            data=json.dumps({"message": "syarat magang"}),
            content_type="application/json",
            HTTP_X_LLM_API_KEY="sk-validformat123",
            HTTP_X_LLM_PROVIDER="evil_custom_url",
        )
        self.assertEqual(bad_provider.status_code, 400)

        bad_key = self.client.post(
            "/api/chat/",
            data=json.dumps({"message": "syarat magang"}),
            content_type="application/json",
            HTTP_X_LLM_API_KEY="sk-has space\ninjection",
        )
        self.assertEqual(bad_key.status_code, 400)

    def test_observability_healthz_and_readyz_probes(self):
        res_healthz = self.client.get("/healthz/")
        self.assertEqual(res_healthz.status_code, 200)
        self.assertEqual(res_healthz.json()["status"], "ok")
        self.assertTrue(res_healthz.has_header("X-Request-ID"))

        res_readyz = self.client.get("/readyz/")
        self.assertEqual(res_readyz.status_code, 200)
        self.assertEqual(res_readyz.json()["status"], "ready")
        self.assertEqual(res_readyz.json()["checks"]["database"], "connected")
        self.assertEqual(res_readyz.json()["checks"]["cache"], "connected")
        self.assertTrue(res_readyz.has_header("X-Request-ID"))

    def test_faq_list_etag_and_304_caching(self):
        res1 = self.client.get("/api/faqs/")
        self.assertEqual(res1.status_code, 200)
        self.assertTrue(res1.has_header("ETag"))
        self.assertIn("public", res1["Cache-Control"])
        etag = res1["ETag"]

        # Request ulang dengan If-None-Match harus mengembalikan 304 Not Modified
        res2 = self.client.get("/api/faqs/", HTTP_IF_NONE_MATCH=etag)
        self.assertEqual(res2.status_code, 304)
        self.assertEqual(res2["ETag"], etag)

        # Request dengan ETag basi ("faq-v1") dari sesi lama harus mengembalikan 200 OK
        res3 = self.client.get("/api/faqs/", HTTP_IF_NONE_MATCH='"faq-v1"')
        self.assertEqual(res3.status_code, 200)
        self.assertNotEqual(res3["ETag"], '"faq-v1"')

    def test_ttl_jitter_distribution(self):
        base_ttl = 300
        values = [_with_ttl_jitter(base_ttl, 0.15) for _ in range(50)]
        self.assertTrue(all(255 <= val <= 345 for val in values))
        self.assertGreater(len(set(values)), 5)

    def test_chat_api_rate_limiter_exceeded(self):
        cache.clear()
        client_ip = "192.168.1.100"
        with patch("faq.views.generate_rag_answer") as mocked_llm:
            mocked_llm.return_value = {
                "reply": "Jawaban uji.",
                "mode": "rag_llm",
                "model": "gemini-3-flash-preview",
                "sources": [],
                "cached": False,
            }
            # Kirim 30 permintaan sah
            for _ in range(30):
                res = self.client.post(
                    "/api/chat/",
                    data=json.dumps({"message": "syarat magang"}),
                    content_type="application/json",
                    REMOTE_ADDR=client_ip,
                )
                self.assertEqual(res.status_code, 200)

            # Permintaan ke-31 harus ditolak dengan 429 RATE_LIMIT_EXCEEDED
            res_blocked = self.client.post(
                "/api/chat/",
                data=json.dumps({"message": "syarat magang"}),
                content_type="application/json",
                REMOTE_ADDR=client_ip,
            )
            self.assertEqual(res_blocked.status_code, 429)
            self.assertEqual(res_blocked.json()["error_code"], "RATE_LIMIT_EXCEEDED")

    def test_client_ip_proxy_trust_guard(self):
        from django.test.client import RequestFactory
        from faq.views import _get_client_ip

        rf = RequestFactory()
        req = rf.get(
            "/api/chat/",
            HTTP_X_FORWARDED_FOR="10.0.0.1, 10.0.0.2",
            REMOTE_ADDR="192.168.1.50",
        )

        with patch.dict(os.environ, {"VERCEL": "", "DJANGO_TRUST_X_FORWARDED_FOR": "false"}):
            self.assertEqual(_get_client_ip(req), "192.168.1.50")

        with patch.dict(os.environ, {"VERCEL": "1"}):
            self.assertEqual(_get_client_ip(req), "10.0.0.1")

    def test_llm_request_json_transient_retry_and_backoff(self):
        attempt_count = 0

        def flaky_opener(req, timeout=15):
            nonlocal attempt_count
            attempt_count += 1
            if attempt_count == 1:
                raise urllib.error.HTTPError(
                    req.full_url, 503, "Service Unavailable", {}, io.BytesIO(b"Busy")
                )
            mock_resp = MagicMock()
            mock_resp.read.return_value = b'{"result": "success"}'
            mock_resp.__enter__.return_value = mock_resp
            mock_resp.__exit__.return_value = None
            return mock_resp

        with patch("time.sleep") as mocked_sleep:
            res = _request_json(
                "https://api.openai.com/v1/models",
                headers={},
                method="GET",
                opener=flaky_opener,
                max_retries=1,
            )
            self.assertEqual(res, {"result": "success"})
            self.assertEqual(attempt_count, 2)
            mocked_sleep.assert_called_once()

    def test_clean_model_output_removes_unclosed_tags(self):
        sample = "Berikut daftar: <ul><li>Sistem Pakar</li><li>Machine Learning</li></ul><i>"
        cleaned = _clean_model_output(sample)
        self.assertNotIn("<ul>", cleaned)
        self.assertNotIn("<li>", cleaned)
        self.assertNotIn("<i>", cleaned)
        self.assertIn("• Sistem Pakar", cleaned)
        self.assertIn("• Machine Learning", cleaned)

    def test_chrome_devtools_well_known_returns_empty_json(self):
        res = self.client.get("/.well-known/appspecific/com.chrome.devtools.json")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json(), {})

    def test_working_model_affinity_avoids_repeated_404s(self):
        cache.clear()
        called_models: list[str] = []

        def fake_opener(req, timeout=15):
            payload = json.loads(req.data.decode("utf-8"))
            model_id = payload["model"]
            called_models.append(model_id)
            if model_id == "openai/gpt-oss-120b":
                raise urllib.error.HTTPError(
                    req.full_url, 404, "Not Found", {}, io.BytesIO(b"Model not found")
                )
            mock_resp = MagicMock()
            mock_resp.read.return_value = json.dumps(
                {"choices": [{"message": {"content": "Jawaban valid."}}]}
            ).encode("utf-8")
            mock_resp.__enter__.return_value = mock_resp
            mock_resp.__exit__.return_value = None
            return mock_resp

        faqs = retrieve_faqs("perbedaan psikiater dan psikolog")
        first = generate_rag_answer(
            "pertanyaan satu",
            faqs,
            api_key="gsk_AffinityTestKey998877",
            provider="groq",
            http_opener=fake_opener,
        )
        self.assertEqual(first["mode"], "rag_llm")
        self.assertEqual(first["model"], "llama-3.3-70b-versatile")
        self.assertEqual(called_models, ["openai/gpt-oss-120b", "llama-3.3-70b-versatile"])

        # Panggilan kedua langsung memakai llama-3.3-70b-versatile tanpa mengulang 404
        called_models.clear()
        second = generate_rag_answer(
            "pertanyaan dua berbeda",
            faqs,
            api_key="gsk_AffinityTestKey998877",
            provider="groq",
            http_opener=fake_opener,
        )
        self.assertEqual(second["mode"], "rag_llm")
        self.assertEqual(second["model"], "llama-3.3-70b-versatile")
        self.assertEqual(called_models, ["llama-3.3-70b-versatile"])

