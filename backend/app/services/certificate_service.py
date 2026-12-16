"""Certificates: eligibility (all pages of a course read), unique verification code, PDF rendering.

PDF design: drawn with reportlab. If you place a Canva-exported image at
backend/assets/certificates/template.png it is used as the full-page background instead of the
built-in border. Optional signature images: assets/certificates/signatures/signer1.png .. signer3.png
(otherwise a handwritten-style signature is drawn from the signer's name)."""
import io
import secrets
from functools import lru_cache
from datetime import datetime
from pathlib import Path

from reportlab.graphics import renderPDF
from reportlab.graphics.barcode import qr
from reportlab.graphics.shapes import Drawing
from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen import canvas
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.certificate import Certificate
from app.models.course import Course
from app.models.user import User
from app.services import progress_service

ASSETS_DIR = Path(__file__).resolve().parents[2] / "assets" / "certificates"
NAVY = HexColor("#1b2a49")
GOLD = HexColor("#b8892b")
CREAM = HexColor("#fffdf6")
GREY = HexColor("#555555")


class CertificateError(Exception):
    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def check_eligibility(db: Session, user: User, course: Course) -> tuple[bool, int, int]:
    read, total = progress_service.course_counts(db, user.id, course.id)
    return (total > 0 and read >= total), read, total


def get_certificate(db: Session, user_id: int, course_id: int) -> Certificate | None:
    return db.scalar(select(Certificate).where(Certificate.user_id == user_id, Certificate.course_id == course_id))


def _new_code() -> str:
    raw = secrets.token_hex(6).upper()  # 12 hex chars
    return f"WL-{raw[:4]}-{raw[4:8]}-{raw[8:]}"


def issue_certificate(db: Session, user: User, course: Course) -> Certificate:
    """Idempotent: returns the existing certificate if one was already issued."""
    existing = get_certificate(db, user.id, course.id)
    if existing is not None:
        return existing
    eligible, read, total = check_eligibility(db, user, course)
    if not eligible:
        raise CertificateError(f"Finish the course first: {read}/{total} pages read", 403)

    for _ in range(5):  # retry on the (astronomically unlikely) code collision or a double-click race
        cert = Certificate(user_id=user.id, course_id=course.id, code=_new_code(), recipient_name=user.full_name.strip())
        db.add(cert)
        try:
            db.commit()
            db.refresh(cert)
            return cert
        except IntegrityError:
            db.rollback()
            existing = get_certificate(db, user.id, course.id)
            if existing is not None:
                return existing
    raise CertificateError("Could not issue the certificate, please try again", 500)


def _safe(text: str) -> str:
    """The built-in PDF fonts only cover Latin characters; replace anything else instead of crashing."""
    return text.encode("latin-1", "replace").decode("latin-1")


def _fit_font_size(text: str, font: str, max_size: float, max_width: float, min_size: float = 12) -> float:
    size = max_size
    while size > min_size and stringWidth(text, font, size) > max_width:
        size -= 1
    return size


@lru_cache(maxsize=16)
def _load_signature(path: str, mtime: float) -> ImageReader:
    """Open a signature image and crop away the empty margin around the ink, so the signature fills
    its box instead of being tiny inside a big transparent/white canvas. (mtime only busts the cache.)"""
    from PIL import Image

    img = Image.open(path).convert("RGBA")
    px = img.load()
    w, h = img.size
    xs, ys = [], []
    for y in range(h):
        for x in range(w):
            r, g, b, a = px[x, y]
            if a > 40 and (r + g + b) / 3 < 200:  # visible, non-white pixel = ink
                xs.append(x)
                ys.append(y)
    if xs:
        pad = max(4, int(0.03 * max(w, h)))
        box = (max(min(xs) - pad, 0), max(min(ys) - pad, 0), min(max(xs) + pad, w), min(max(ys) + pad, h))
        img = img.crop(box)
    return ImageReader(img)


def render_pdf(cert: Certificate, course_title: str) -> bytes:
    width, height = landscape(A4)
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=(width, height))
    c.setTitle(f"Certificate {cert.code}")
    c.setAuthor(settings.CERT_ISSUER_NAME)
    cx = width / 2

    template = ASSETS_DIR / "template.png"
    if template.exists():
        c.drawImage(str(template), 0, 0, width=width, height=height)
    else:
        c.setFillColor(CREAM)
        c.rect(0, 0, width, height, stroke=0, fill=1)
        c.setStrokeColor(NAVY)
        c.setLineWidth(6)
        c.rect(24, 24, width - 48, height - 48)
        c.setStrokeColor(GOLD)
        c.setLineWidth(1.5)
        c.rect(36, 36, width - 72, height - 72)
        for x, y in ((36, 36), (width - 36, 36), (36, height - 36), (width - 36, height - 36)):
            c.setFillColor(GOLD)
            c.circle(x, y, 6, stroke=0, fill=1)

    # ---- heading
    c.setFillColor(GOLD)
    c.setFont("Helvetica-Bold", 13)
    c.drawCentredString(cx, height - 85, _safe(settings.CERT_ISSUER_NAME.upper()))
    c.setFillColor(NAVY)
    c.setFont("Times-Bold", 40)
    c.drawCentredString(cx, height - 140, "CERTIFICATE OF COMPLETION")
    c.setStrokeColor(GOLD)
    c.setLineWidth(1.2)
    c.line(cx - 130, height - 156, cx + 130, height - 156)

    # ---- body
    c.setFillColor(GREY)
    c.setFont("Helvetica", 14)
    c.drawCentredString(cx, height - 200, "This is to certify that")

    name = _safe(cert.recipient_name)
    size = _fit_font_size(name, "Times-BoldItalic", 44, width - 200)
    c.setFillColor(NAVY)
    c.setFont("Times-BoldItalic", size)
    c.drawCentredString(cx, height - 252, name)
    name_w = stringWidth(name, "Times-BoldItalic", size)
    c.setStrokeColor(GOLD)
    c.line(cx - name_w / 2 - 20, height - 262, cx + name_w / 2 + 20, height - 262)

    c.setFillColor(GREY)
    c.setFont("Helvetica", 14)
    c.drawCentredString(cx, height - 296, "has successfully completed the course")

    course_txt = _safe(course_title)
    csize = _fit_font_size(course_txt, "Helvetica-Bold", 26, width - 200)
    c.setFillColor(NAVY)
    c.setFont("Helvetica-Bold", csize)
    c.drawCentredString(cx, height - 334, course_txt)

    issued: datetime = cert.issued_at
    c.setFillColor(GREY)
    c.setFont("Helvetica", 11)
    c.drawCentredString(cx, height - 366, f"Issued on {issued.strftime('%d %B %Y')}")

    # ---- signatures (up to 3)
    signers = settings.cert_signers_list
    n = max(len(signers), 1)
    slot_w = (width - 200) / n
    base_y = 110
    for i, (signer, role) in enumerate(signers):
        sx = 100 + slot_w * i + slot_w / 2
        sig_path = getattr(settings, f"CERT_SIGNATURE_{i + 1}", "")
        sig_img = Path(sig_path) if sig_path else Path(
            f"assets/certificates/signatures/signer{i + 1}.png"
        )
        if not sig_img.is_absolute():
            sig_img = Path(__file__).resolve().parents[2] / sig_img
        if sig_img.exists():
            try:
                reader = _load_signature(str(sig_img), sig_img.stat().st_mtime)
            except Exception:  # unreadable image: fall back to the file path as-is
                reader = str(sig_img)
            # Box above the signature line; the cropped signature is scaled to fill it.
            c.drawImage(
                reader,
                sx - 90,
                base_y + 3,
                width=180,
                height=66,
                preserveAspectRatio=True,
                anchor="s",
                mask="auto",
            )
        c.setStrokeColor(NAVY)
        c.setLineWidth(0.8)
        c.line(sx - 70, base_y, sx + 70, base_y)
        c.setFillColor(NAVY)
        c.setFont("Helvetica-Bold", 10)
        c.drawCentredString(sx, base_y - 14, _safe(signer))
        c.setFillColor(GREY)
        c.setFont("Helvetica", 9)
        c.drawCentredString(sx, base_y - 27, _safe(role))

    # ---- verification: code + QR
    c.setFillColor(GREY)
    c.setFont("Helvetica", 9)
    c.drawString(60, 52, f"Certificate ID: {cert.code}")
    c.drawString(60, 41, "Verify at the link in the QR code")
    verify_url = settings.CERT_VERIFY_URL.replace("{code}", cert.code)
    widget = qr.QrCodeWidget(verify_url)
    x1, y1, x2, y2 = widget.getBounds()
    size_qr = 62
    d = Drawing(size_qr, size_qr, transform=[size_qr / (x2 - x1), 0, 0, size_qr / (y2 - y1), 0, 0])
    d.add(widget)
    renderPDF.draw(d, c, width - 60 - size_qr, 40)

    c.showPage()
    c.save()
    return buf.getvalue()