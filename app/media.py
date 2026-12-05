from io import BytesIO
from pathlib import Path
import secrets
import warnings

from flask import current_app
from PIL import Image, ImageOps, UnidentifiedImageError

from .validation import ValidationError


def store_image(upload):
    if not upload or not upload.filename:
        return None
    raw = upload.stream.read(8 * 1024 * 1024 + 1)
    if len(raw) > 8 * 1024 * 1024:
        raise ValidationError('이미지는 파일당 8MB 이하로 등록해 주세요.')
    try:
        with warnings.catch_warnings():
            warnings.simplefilter('error', Image.DecompressionBombWarning)
            with Image.open(BytesIO(raw)) as source:
                if source.format not in ('JPEG', 'PNG', 'WEBP') or source.width * source.height > 25000000:
                    raise ValidationError('JPG, PNG, WebP 이미지(2,500만 화소 이하)만 등록할 수 있습니다.')
                source.load()
                image = ImageOps.exif_transpose(source).convert('RGB')
                image.thumbnail((2000, 10000))
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError, Image.DecompressionBombWarning):
        raise ValidationError('올바른 JPG, PNG, WebP 이미지 파일을 선택해 주세요.') from None
    directory = Path(current_app.config['UPLOAD_FOLDER'])
    directory.mkdir(parents=True, exist_ok=True)
    name = secrets.token_hex(20) + '.webp'
    image.save(directory / name, 'WEBP', quality=88)
    return 'uploads/' + name
