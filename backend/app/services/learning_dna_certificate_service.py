import logging
import os
import secrets
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

from db import supabase
from app.repositories.admissions_repository_fixed import admissions_repository_fixed as admissions_repository
from reportlab.graphics import renderPDF
from reportlab.graphics.barcode.qr import QrCodeWidget
from reportlab.graphics.shapes import Drawing
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

logger = logging.getLogger(__name__)


class CertificateGenerationError(RuntimeError):
    """Raised when certificate generation fails."""


@dataclass
class PrivateAccessRecord:
    file_path: str
    expires_at: float


class LearningDNACertificateService:
    def __init__(self, output_dir: str = "pdfs/learning_dna_certificates"):
        self.output_dir = output_dir
        self.private_tokens: dict[str, PrivateAccessRecord] = {}
        os.makedirs(self.output_dir, exist_ok=True)

    def generate_certificate(
        self,
        *,
        student_id: int,
        student_name: str,
        learning_profile: dict[str, Any],
        scores: dict[str, int],
        ai_summary: str,
        base_url: str,
        access_level: str = "public",
        expires_in_seconds: int = 3600,
    ) -> dict[str, Any]:
        self._validate_payload(learning_profile, scores, ai_summary, access_level)

        timestamp = int(time.time())
        safe_name = "".join(ch for ch in student_name if ch.isalnum() or ch in ("-", "_")).strip() or "student"
        from uuid import uuid4
        file_name = f"lumora-{uuid4().hex}.pdf"
        file_path = os.path.join(self.output_dir, file_name)
        dashboard_url = f"{base_url.rstrip('/')}/static/index.html"

        try:
            self._render_pdf(
                file_path=file_path,
                student_id=student_id,
                student_name=student_name,
                learning_profile=learning_profile,
                scores=scores,
                ai_summary=ai_summary,
                dashboard_url=dashboard_url,
            )
        except Exception as exc:
            logger.exception("Failed to generate Learning DNA certificate")
            raise CertificateGenerationError("Failed to generate Learning DNA certificate.") from exc

        response = {
            "file_name": file_name,
            "file_path": file_path,
            "download_url": f"{base_url.rstrip('/')}/{file_path.replace(os.sep, '/')}",
            "access_level": access_level,
        }

        if access_level == "private":
            token = secrets.token_urlsafe(24)
            token_expires_at = time.time() + max(60, expires_in_seconds)
            self.private_tokens[token] = PrivateAccessRecord(
                file_path=file_path,
                expires_at=token_expires_at,
            )
            response["private_download_token"] = token
            response["download_url"] = f"{base_url.rstrip('/')}/learning-dna/certificate/download/{token}"
        else:
            token = None
            token_expires_at = None

        self._persist_certificate_metadata(
            student_id=student_id,
            student_name=student_name,
            learning_profile=learning_profile,
            scores=scores,
            ai_summary=ai_summary,
            access_level=access_level,
            file_path=file_path,
            public_url=response["download_url"],
            private_token=token,
            token_expires_at_epoch=token_expires_at,
        )
        return response

    def resolve_private_download(self, token: str) -> str:
        record = self.private_tokens.get(token)
        if not record:
            raise CertificateGenerationError("Invalid download token.")
        if time.time() > record.expires_at:
            self.private_tokens.pop(token, None)
            raise CertificateGenerationError("Download token expired.")
        if not os.path.exists(record.file_path):
            raise CertificateGenerationError("Certificate file not found.")
        return record.file_path

    def _validate_payload(
        self,
        learning_profile: dict[str, Any],
        scores: dict[str, int],
        ai_summary: str,
        access_level: str,
    ) -> None:
        required_profile = [
            "learning_archetype",
            "strengths",
            "growth_areas",
            "subject_recommendations",
            "aptitude_narrative_summary",
            "confidence_score",
        ]
        for key in required_profile:
            if key not in learning_profile:
                raise CertificateGenerationError(f"Missing learning_profile key: {key}")

        if len(scores)!=5:
            raise CertificateGenerationError("Five topic scores are required.")
        for key in scores:
            score_value = int(scores[key])
            if score_value < 0 or score_value > 100:
                raise CertificateGenerationError(f"Score out of range for '{key}'")

        if not ai_summary.strip():
            raise CertificateGenerationError("AI summary cannot be empty.")
        if access_level not in ("public", "private"):
            raise CertificateGenerationError("access_level must be 'public' or 'private'.")

    def _render_pdf(
        self,
        *,
        file_path: str,
        student_id: int,
        student_name: str,
        learning_profile: dict[str, Any],
        scores: dict[str, int],
        ai_summary: str,
        dashboard_url: str,
    ) -> None:
        doc = SimpleDocTemplate(
            file_path,
            pagesize=A4,
            rightMargin=1.5 * cm,
            leftMargin=1.5 * cm,
            topMargin=1.5 * cm,
            bottomMargin=1.5 * cm,
        )
        styles = getSampleStyleSheet()
        title_style = ParagraphStyle(
            "TitleStyle",
            parent=styles["Title"],
            fontSize=24,
            textColor=colors.HexColor("#1E3A8A"),
            spaceAfter=10,
        )
        section_style = ParagraphStyle(
            "SectionStyle",
            parent=styles["Heading2"],
            fontSize=13,
            textColor=colors.HexColor("#0F172A"),
            spaceBefore=10,
            spaceAfter=6,
        )
        body_style = ParagraphStyle(
            "BodyStyle",
            parent=styles["Normal"],
            fontSize=10,
            leading=14,
        )

        elements: list[Any] = []
        elements.append(Paragraph("ORCHESTRIX | Discovery Certificate", title_style))
        elements.append(Paragraph("Subject assessment and learning review", body_style))
        elements.append(Spacer(1, 0.4 * cm))

        profile_table_data = [
            ["Student Name", student_name],
            ["Student ID", str(student_id)],
            ["Assessment", learning_profile["learning_archetype"]],
            [learning_profile.get("score_label","Confidence Score"), f"{float(learning_profile['confidence_score']) * 100:.0f}%"],
        ]
        profile_table = Table(profile_table_data, colWidths=[5 * cm, 11.5 * cm])
        profile_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#E2E8F0")),
                    ("TEXTCOLOR", (0, 0), (-1, -1), colors.HexColor("#111827")),
                    ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                    ("FONTSIZE", (0, 0), (-1, -1), 10),
                    ("GRID", (0, 0), (-1, -1), 0.8, colors.HexColor("#CBD5E1")),
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                    ("ROWBACKGROUNDS", (0, 0), (-1, -1), [colors.HexColor("#F8FAFC"), colors.white]),
                ]
            )
        )
        elements.append(profile_table)
        elements.append(Spacer(1, 0.3 * cm))

        elements.append(Paragraph("Strengths", section_style))
        elements.append(Paragraph(self._to_bullets(learning_profile["strengths"]), body_style))
        elements.append(Paragraph("Recommendations", section_style))
        elements.append(Paragraph(self._to_bullets(learning_profile["subject_recommendations"]), body_style))
        elements.append(Paragraph("Growth Areas", section_style))
        elements.append(Paragraph(self._to_bullets(learning_profile["growth_areas"]), body_style))
        elements.append(Spacer(1, 0.2 * cm))

        elements.append(Paragraph("Score Visualization", section_style))
        score_rows = [["Competency", "Score", "Performance Bar"]]
        for key, value in scores.items():
            score_rows.append([self._humanize(key), f"{value}%", self._progress_bar(value)])
        score_table = Table(score_rows, colWidths=[5.5 * cm, 2.5 * cm, 8.5 * cm])
        score_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0F172A")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("GRID", (0, 0), (-1, -1), 0.6, colors.HexColor("#CBD5E1")),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.HexColor("#F8FAFC"), colors.white]),
                ]
            )
        )
        elements.append(score_table)
        elements.append(Spacer(1, 0.3 * cm))

        elements.append(Paragraph("Learning review", section_style))
        elements.append(Paragraph(self._safe_text(ai_summary), body_style))
        elements.append(Spacer(1, 0.4 * cm))

        qr_widget = QrCodeWidget(dashboard_url)
        bounds = qr_widget.getBounds()
        width = bounds[2] - bounds[0]
        height = bounds[3] - bounds[1]
        d = Drawing(2.8 * cm, 2.8 * cm, transform=[2.8 * cm / width, 0, 0, 2.8 * cm / height, 0, 0])
        d.add(qr_widget)
        elements.append(Paragraph("Scan QR to open dashboard", body_style))
        elements.append(Spacer(1, 0.1 * cm))
        elements.append(d)
        elements.append(Paragraph(f"Dashboard URL: {dashboard_url}", body_style))

        doc.build(elements)

    def _safe_text(self, text: str) -> str:
        return (
            text.replace("&", "&amp;")
            .replace("<", "&lt;")
            .replace(">", "&gt;")
            .replace("\n", "<br/>")
        )

    def _to_bullets(self, items: list[str]) -> str:
        cleaned = [self._safe_text(str(item)) for item in items if str(item).strip()]
        if not cleaned:
            return "- Not available"
        return "<br/>".join([f"• {item}" for item in cleaned])

    def _progress_bar(self, score: int) -> str:
        from reportlab.graphics.shapes import Rect
        bar=Drawing(202,10)
        bar.add(Rect(0,1,202,8,strokeColor=None,fillColor=colors.HexColor("#DFE6F4")))
        if score:
            bar.add(Rect(0,1,202*score/100,8,strokeColor=None,fillColor=colors.HexColor("#5452C9")))
        return bar

    def _humanize(self, key: str) -> str:
        return key.replace("_", " ").title()

    def _persist_certificate_metadata(
        self,
        *,
        student_id: int,
        student_name: str,
        learning_profile: dict[str, Any],
        scores: dict[str, int],
        ai_summary: str,
        access_level: str,
        file_path: str,
        public_url: str,
        private_token: str | None,
        token_expires_at_epoch: float | None,
    ) -> None:
        payload = {
            "student_id": student_id,
            "student_name": student_name,
            "learning_profile": learning_profile,
            "scores": scores,
            "ai_summary": ai_summary,
            "access_level": access_level,
            "file_path": file_path,
            "public_url": public_url,
            "created_at_epoch": int(time.time()),
        }
        try:
            # Backward-compatible legacy log table.
            supabase.table("learning_dna_certificates").insert(payload).execute()
        except Exception:
            logger.warning("Could not persist Learning DNA certificate metadata to legacy table.")

        try:
            profile_id = None
            profile_lookup = (
                supabase.table("learning_profiles")
                .select("id")
                .eq("student_id", student_id)
                .order("created_at", desc=True)
                .limit(1)
                .execute()
            )
            if profile_lookup.data:
                profile_id = profile_lookup.data[0].get("id")

            token_expires_at = None
            if token_expires_at_epoch:
                token_expires_at = datetime.fromtimestamp(token_expires_at_epoch, tz=timezone.utc).isoformat()

            if profile_id:
                admissions_repository.create_generated_certificate(
                    learning_profile_id=profile_id,
                    student_id=student_id,
                    file_path=file_path,
                    public_url=public_url,
                    access_level=access_level,
                    private_token=private_token,
                    token_expires_at=token_expires_at,
                    status="generated",
                )
        except Exception:
            logger.warning("Could not persist generated_certificates row to admissions schema.")


learning_dna_certificate_service = LearningDNACertificateService()
