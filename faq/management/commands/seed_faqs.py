import csv
import json
import re
from pathlib import Path

from django.core.management.base import BaseCommand

from faq.models import FAQ
from faq.services.cache import invalidate_faq_cache

_MOJIBAKE_MAP = {
    "â€™": "'",
    "â€˜": "'",
    "â€œ": '"',
    "â€\x9d": '"',
    "â€”": "-",
    "â€“": "-",
    "’": "'",
    "‘": "'",
    "“": '"',
    "”": '"',
    "—": "-",
    "–": "-",
}

# Pemetaan kata kunci bilingual (EN <-> ID) otomatis untuk memperkuat retrieval & pencarian sidebar.
_TOPIC_KEYWORD_HINTS: tuple[tuple[str, str], ...] = (
    ("mental illness", "penyakit mental, gangguan jiwa, kondisi kesehatan mental"),
    ("mental health", "kesehatan mental, kesehatan jiwa"),
    ("warning signs", "tanda bahaya, gejala awal, ciri gangguan mental"),
    ("depression", "depresi, sedih berkepanjangan, murung"),
    ("sadness", "kesedihan, sedih, depresi"),
    ("anxiety", "kecemasan, cemas, khawatir, panik"),
    ("stress", "stres, tekanan mental, tertekan"),
    ("psychiatrist", "psikiater, dokter spesialis jiwa, medis psikiatri"),
    ("psychologist", "psikolog, psikologi, konseling"),
    ("counsell", "konseling, konselor, terapi bicara"),
    ("therap", "terapi, psikoterapi, pengobatan"),
    ("cbt", "cbt, cognitive behavioral therapy, terapi perilaku kognitif, dbt"),
    ("dbt", "dbt, dialectical behavior therapy, cbt, terapi emosi"),
    ("medication", "obat psikiatri, efek samping obat, berhenti minum obat"),
    ("antidepressant", "antidepresan, obat depresi"),
    ("suicide", "bunuh diri, menyakiti diri, krisis darurat, keinginan mati"),
    ("adhd", "adhd, kurang fokus, hiperaktif"),
    ("schizophrenia", "skizofrenia, halusinasi, delusi, psikosis"),
    ("psychosis", "psikosis, halusinasi, delusi, skizofrenia"),
    ("borderline", "bpd, borderline personality disorder, gangguan kepribadian ambang"),
    ("schizoid", "gangguan kepribadian skizoid"),
    ("antisocial", "gangguan kepribadian antisosial"),
    ("obsessive-compulsive", "ocpd, gangguan kepribadian obsesif kompulsif"),
    ("binge-eating", "gangguan makan, binge eating"),
    ("dissociative", "did, kepribadian ganda, disosiatif"),
    ("dysthymia", "distimia, depresi persisten, depresi menahun"),
    ("cyclothymic", "siklotimia, perubahan suasana hati"),
    ("rapid cycling", "rapid cycling, bipolar, perubahan mood cepat"),
    ("prodrome", "prodromal, fase awal gejala"),
    ("grief", "duka, berduka, kehilangan"),
    ("lonely", "kesepian, dukungan sosial, isolasi"),
    ("self-help", "mandiri, panduan mandiri, pemulihan"),
    ("support group", "kelompok dukungan, komunitas pemulihan"),
    ("child", "anak, remaja, orang tua"),
    ("older adults", "lansia, orang tua lanjut usia"),
    ("cannabis", "ganja, kanabis, narkoba"),
    ("cbd oil", "minyak cbd, kanabidiol"),
    ("alcohol", "alkohol, minuman keras, kecanduan"),
    ("drinking", "alkohol, minum berlebih, kecanduan"),
    ("substance", "zat adiktif, narkoba, ketergantungan, adiksi"),
    ("vaping", "vape, rokok elektrik, nikotin"),
    ("paying", "biaya pengobatan, asuransi, bantuan biaya"),
    ("pay for", "biaya pengobatan, pembiayaan perawatan"),
    ("referral", "rujukan medis, surat rujukan dokter"),
    ("msp", "msp, asuransi kesehatan"),
    ("recover", "pulih, kesembuhan, pemulihan"),
    ("prevent", "pencegahan, mencegah gangguan mental"),
    ("causes", "penyebab, faktor risiko, pemicu"),
)


def clean_dataset_text(text: str, multiline: bool = False) -> str:
    """Bersihkan artefak mojibake UTF-8 dan rapikan spasi tanpa mengubah makna jawaban."""
    cleaned = text or ""
    for broken, replacement in _MOJIBAKE_MAP.items():
        cleaned = cleaned.replace(broken, replacement)

    if multiline:
        lines = [" ".join(line.split()) for line in cleaned.splitlines()]
        cleaned = "\n".join(line for line in lines if line)
    else:
        cleaned = " ".join(cleaned.split())
    return cleaned.strip()


def classify_faq_category(question: str) -> str:
    """Kelompokkan pertanyaan FAQ ke dalam 4 kategori topik utama secara deterministik."""
    ql = question.lower()
    if any(
        token in ql
        for token in ("substance", "alcohol", "drinking", "cannabis", "drug", "cbd oil", "vaping")
    ):
        return "substansi"

    if any(
        token in ql
        for token in (
            "treatment",
            "medication",
            "antidepressant",
            "psychiatrist",
            "psychologist",
            "counsellor",
            "counselling",
            "therap",
            "cbt",
            "dbt",
            "inpatient",
            "clinical trial",
            "referral",
            "msp",
            "income assistance",
            "pay for",
            "paying for",
            "professional",
            "local services",
            "get help",
            "wrong",
            "diagnosis",
            "cured",
        )
    ):
        return "penanganan"

    if any(
        token in ql
        for token in (
            "suicide",
            "lonely",
            "social connection",
            "physical health",
            "distraction",
            "reframe",
            "thinking trap",
            "grief",
            "self-help",
            "support group",
            "someone",
            "friend",
            "relative",
            "child or teenager",
            "parents has a mental illness",
            "worried about my mental health",
            "unwell",
            "prevent",
            "what do i do",
            "deal with",
            "keep informed",
            "health information",
            "need a plan",
            "older adults",
            "child and youth",
            "advance directive",
            "coping with a physical",
            "adult in my life",
        )
    ):
        return "dukungan"

    return "dasar"


def extract_bilingual_keywords(question: str) -> str:
    """Bangun daftar kata kunci ID/EN ringkas (<=255 char) dari topik pertanyaan."""
    ql = question.lower()
    collected: list[str] = []
    for marker, id_hints in _TOPIC_KEYWORD_HINTS:
        if marker in ql:
            for item in id_hints.split(","):
                term = item.strip()
                if term and term not in collected:
                    collected.append(term)
    joined = ", ".join(collected)
    return joined[:252].rstrip(", ")


def resolve_dataset_csv_path() -> Path:
    """Cari file Mental_Health_FAQ.csv di faq/data/ atau root proyek."""
    base_dir = Path(__file__).resolve().parents[3]
    candidates = (
        base_dir / "faq" / "data" / "Mental_Health_FAQ.csv",
        base_dir / "Mental_Health_FAQ.csv",
    )
    for path in candidates:
        if path.exists():
            return path
    raise FileNotFoundError(
        "Dataset Mental_Health_FAQ.csv tidak ditemukan di faq/data/ maupun root proyek."
    )


def load_indonesian_question_map() -> dict[str, str]:
    """Muat peta terjemahan Bahasa Indonesia untuk 98 pertanyaan dataset Kaggle."""
    map_path = Path(__file__).resolve().parents[2] / "data" / "questions_id.json"
    if not map_path.exists():
        return {}
    return json.loads(map_path.read_text(encoding="utf-8"))


class Command(BaseCommand):
    help = "Memuat dan mem-preprocess dataset Kaggle Mental_Health_FAQ.csv secara idempoten."

    def add_arguments(self, parser):
        parser.add_argument(
            "--prune",
            action="store_true",
            default=True,
            help="Hapus entri lama yang tidak ada di Mental_Health_FAQ.csv.",
        )

    def handle(self, *args, **options):
        csv_path = resolve_dataset_csv_path()
        with csv_path.open("r", encoding="utf-8", newline="") as f:
            raw_rows = list(csv.DictReader(f))
        id_map = load_indonesian_question_map()

        entries: list[dict] = []
        seen_questions: set[str] = set()
        mojibake_fixed_count = 0

        for row in raw_rows:
            raw_q = row.get("Questions") or ""
            raw_a = row.get("Answers") or ""
            if any(k in raw_q or k in raw_a for k in _MOJIBAKE_MAP):
                mojibake_fixed_count += 1

            question_en = clean_dataset_text(raw_q, multiline=False)[:255]
            answer = clean_dataset_text(raw_a, multiline=True)
            qid = (row.get("Question_ID") or "").strip()
            question_id_text = clean_dataset_text(
                id_map.get(qid, question_en), multiline=False
            )[:255]

            if not question_id_text or not answer or question_id_text in seen_questions:
                continue
            seen_questions.add(question_id_text)

            entries.append(
                {
                    "question": question_id_text,
                    "question_en": question_en,
                    "answer": answer,
                    "category": classify_faq_category(question_en),
                    "keywords": extract_bilingual_keywords(question_en),
                    "source": (
                        f"Kaggle Mental Health FAQ (#{qid})"
                        if qid
                        else "Kaggle Mental Health FAQ"
                    ),
                }
            )

        current_questions = {entry["question"] for entry in entries}
        if options.get("prune", True):
            orphans = FAQ.objects.exclude(question__in=current_questions)
            if orphans.exists():
                orphan_count = orphans.count()
                orphans.delete()
                self.stdout.write(
                    f"Membersihkan {orphan_count} entri FAQ lama yang tidak ada di dataset Kaggle."
                )

        created_count = 0
        updated_count = 0
        for entry in entries:
            _, created = FAQ.objects.update_or_create(
                question=entry["question"],
                defaults={
                    "category": entry["category"],
                    "question_en": entry["question_en"],
                    "keywords": entry["keywords"],
                    "answer": entry["answer"],
                    "source": entry["source"],
                    "is_active": True,
                },
            )
            if created:
                created_count += 1
            else:
                updated_count += 1

        invalidate_faq_cache()
        total = FAQ.objects.filter(is_active=True).count()
        self.stdout.write(
            self.style.SUCCESS(
                f"Seed Kaggle Mental_Health_FAQ selesai: {created_count} dibuat, "
                f"{updated_count} diperbarui (mojibake dibersihkan pada {mojibake_fixed_count} baris, total aktif: {total})."
            )
        )
