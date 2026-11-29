from django.db import models


class FAQ(models.Model):
    """Entri basis pengetahuan FAQ Kesehatan Mental (Dataset Kaggle Mental_Health_FAQ)."""

    CATEGORY_CHOICES = [
        ("dasar", "Konsep Dasar & Gejala"),
        ("penanganan", "Terapi, Obat & Layanan"),
        ("dukungan", "Dukungan Diri & Krisis"),
        ("substansi", "Zat Adiktif & Gaya Hidup"),
    ]

    category = models.CharField(max_length=20, choices=CATEGORY_CHOICES, default="dasar")
    question = models.CharField(max_length=255, unique=True)
    question_en = models.CharField(
        max_length=255,
        blank=True,
        help_text="Judul pertanyaan asli berbahasa Inggris dari dataset Kaggle untuk pencocokan TF-IDF bilingual.",
    )
    keywords = models.CharField(
        max_length=255,
        blank=True,
        help_text="Kata kunci atau sinonim bilingual (ID/EN) pemisah koma untuk membantu pencocokan TF-IDF.",
    )
    answer = models.TextField()
    source = models.CharField(max_length=120, default="Kaggle Mental Health FAQ")
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["category", "id"]
        verbose_name = "Entri FAQ"
        verbose_name_plural = "Daftar FAQ"
        indexes = [
            models.Index(
                fields=["is_active", "category", "id"],
                name="idx_faq_active_cat_id",
            ),
        ]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(
                    category__in=["dasar", "penanganan", "dukungan", "substansi"]
                ),
                name="chk_faq_valid_category",
            ),
            models.CheckConstraint(
                condition=~models.Q(question=""),
                name="chk_faq_question_not_empty",
            ),
            models.CheckConstraint(
                condition=~models.Q(answer=""),
                name="chk_faq_answer_not_empty",
            ),
        ]

    def __str__(self) -> str:
        return f"[{self.get_category_display()}] {self.question}"
