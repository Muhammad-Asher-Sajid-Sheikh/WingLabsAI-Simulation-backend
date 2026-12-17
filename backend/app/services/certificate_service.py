"""Certificates: eligibility (all pages of a course read), unique verification code, PDF rendering.

PDF design: white page, gold frame, black/gold corner sweeps, gold medal; drawn with reportlab.
An image at assets/certificates/template.png replaces the built-in background.
Signers: assets/certificates/signers.json, images in assets/certificates/signatures/.
To change a signer, edit the JSON and add a NEW image file; keep old images for old certificates."""
import io
import json
import math
import secrets
from functools import lru_cache
from datetime import datetime
from pathlib import Path

from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfbase.ttfonts import TTFont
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
INK = HexColor("#2b2b2b")
GOLD = HexColor("#b8892b")
GOLD_DARK = HexColor("#a8741a")
GOLD_LIGHT = HexColor("#f6d469")
WHITE = HexColor("#ffffff")
GREY = HexColor("#555555")

for _name in ("Poppins-Regular", "Poppins-Medium", "GreatVibes-Regular"):
    pdfmetrics.registerFont(TTFont(_name, str(ASSETS_DIR / "fonts" / f"{_name}.ttf")))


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


def load_signers() -> list[dict]:
    """The current signers (up to 3), read fresh so edits need no restart."""
    try:
        data = json.loads((ASSETS_DIR / "signers.json").read_text(encoding="utf-8"))
        signers = [{"name": s["name"], "role": s["role"], "signature": s["signature"]} for s in data][:3]
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise CertificateError("Certificate signers are not set up correctly (check signers.json)", 500) from exc
    return signers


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

    signers = load_signers()
    for _ in range(5):  # retry on the (astronomically unlikely) code collision or a double-click race
        cert = Certificate(user_id=user.id, course_id=course.id, code=_new_code(), recipient_name=user.full_name.strip(), signers=signers)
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


def _gold_fill(c: canvas.Canvas, path, x0: float, y0: float, x1: float, y1: float) -> None:
    c.saveState()
    c.clipPath(path, stroke=0, fill=0)
    c.linearGradient(x0, y0, x1, y1, (GOLD_DARK, GOLD_LIGHT, GOLD_DARK, GOLD_LIGHT), extend=True)
    c.restoreState()


def _corner_sweep(c: canvas.Canvas) -> None:
    """Black and gold curves in the bottom-left corner (rotated 180 degrees for the top-right one)."""

    def region(x: float, y: float):
        p = c.beginPath()
        p.moveTo(0, 0)
        p.lineTo(x, 0)
        p.curveTo(x * 0.6, y * 0.12, x * 0.12, y * 0.45, 0, y)
        p.close()
        return p

    _gold_fill(c, region(290, 290), 0, 290, 290, 0)
    c.setFillColor(WHITE)
    c.drawPath(region(255, 262), stroke=0, fill=1)
    _gold_fill(c, region(238, 248), 0, 0, 200, 200)
    c.setFillColor(INK)
    c.drawPath(region(205, 225), stroke=0, fill=1)


def _draw_background(c: canvas.Canvas, width: float, height: float) -> None:
    c.setFillColor(WHITE)
    c.rect(0, 0, width, height, stroke=0, fill=1)
    c.setStrokeColor(GOLD)
    c.setLineWidth(3)
    c.rect(18, 18, width - 36, height - 36)
    c.setLineWidth(0.8)
    c.rect(26, 26, width - 52, height - 52)
    _corner_sweep(c)
    c.saveState()
    c.translate(width, height)
    c.rotate(180)
    _corner_sweep(c)
    c.restoreState()


def _draw_medal(c: canvas.Canvas, x: float, y: float) -> None:
    for side in (-1, 1):  # ribbon tails
        p = c.beginPath()
        p.moveTo(x + side * 3, y - 20)
        p.lineTo(x + side * 24, y - 26)
        p.lineTo(x + side * 34, y - 70)
        p.lineTo(x + side * 23, y - 61)
        p.lineTo(x + side * 14, y - 72)
        p.close()
        _gold_fill(c, p, x - 34, y - 72, x + 34, y - 20)

    edge = c.beginPath()  # scalloped rim
    for k in range(24):
        ang = 2 * math.pi * k / 24
        edge.circle(x + 36 * math.cos(ang), y + 36 * math.sin(ang), 6)
    c.setFillColor(GOLD)
    c.drawPath(edge, stroke=0, fill=1)
    for radius, start, end in ((38, -1, 1), (27, 1, -1)):
        p = c.beginPath()
        p.circle(x, y, radius)
        _gold_fill(c, p, x + start * radius, y - radius, x + end * radius, y + radius)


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
        _draw_background(c, width, height)
        _draw_medal(c, 108, height - 108)

    def centred(text, font, size, y, color):
        c.setFillColor(color)
        c.setFont(font, size)
        c.drawCentredString(cx, y, text)

    # ---- heading
    centred(_safe(settings.CERT_ISSUER_NAME.upper()), "Poppins-Medium", 10, height - 62, GOLD)
    centred("CERTIFICATE", "Times-Roman", 50, height - 116, INK)
    centred("OF COMPLETION", "Poppins-Regular", 15, height - 142, INK)

    # divider with a small diamond
    y = height - 168
    c.setStrokeColor(GOLD)
    c.setLineWidth(1)
    c.line(cx - 140, y, cx - 14, y)
    c.line(cx + 14, y, cx + 140, y)
    diamond = c.beginPath()
    diamond.moveTo(cx - 9, y)
    diamond.lineTo(cx, y + 7)
    diamond.lineTo(cx + 9, y)
    diamond.lineTo(cx, y - 7)
    diamond.close()
    c.setFillColor(GOLD)
    c.drawPath(diamond, stroke=0, fill=1)

    # ---- body
    centred("This certificate is proudly presented to", "Poppins-Regular", 12, height - 202, GREY)
    name = _safe(cert.recipient_name)
    size = _fit_font_size(name, "GreatVibes-Regular", 52, width - 260)
    centred(name, "GreatVibes-Regular", size, height - 258, GOLD)
    c.setLineWidth(0.8)
    c.line(cx - 165, height - 274, cx + 165, height - 274)

    centred("for successfully completing the course", "Poppins-Regular", 12, height - 306, GREY)
    course_txt = _safe(course_title)
    csize = _fit_font_size(course_txt, "Poppins-Medium", 24, width - 240)
    centred(course_txt, "Poppins-Medium", csize, height - 342, INK)
    issued: datetime = cert.issued_at
    centred(f"Issued on {issued.strftime('%d %B %Y')}", "Poppins-Regular", 10, height - 368, GREY)

    # ---- signatures: the ones saved on this certificate
    signers = cert.signers if cert.signers is not None else load_signers()
    slot_w = (width - 260) / max(len(signers), 1)
    base_y = 96
    for i, signer in enumerate(signers):
        sx = 130 + slot_w * i + slot_w / 2
        sig_img = ASSETS_DIR / "signatures" / signer["signature"]
        if sig_img.is_file():
            try:
                reader = _load_signature(str(sig_img), sig_img.stat().st_mtime)
            except Exception:  # unreadable image: fall back to the file path as-is
                reader = str(sig_img)
            # Box above the signature line; the cropped signature is scaled to fill it.
            c.drawImage(reader, sx - 90, base_y + 3, width=180, height=66,
                        preserveAspectRatio=True, anchor="s", mask="auto")
        c.setStrokeColor(GOLD)
        c.setLineWidth(0.8)
        c.line(sx - 70, base_y, sx + 70, base_y)
        c.setFillColor(INK)
        c.setFont("Poppins-Medium", 10)
        c.drawCentredString(sx, base_y - 14, _safe(signer["name"]))
        c.setFillColor(GREY)
        c.setFont("Poppins-Regular", 9)
        c.drawCentredString(sx, base_y - 27, _safe(signer["role"]))

    # ---- certificate ID
    c.setFillColor(GREY)
    c.setFont("Poppins-Regular", 8)
    c.drawCentredString(cx, 40, f"Certificate ID: {cert.code}")

    c.showPage()
    c.save()
    return buf.getvalue()
