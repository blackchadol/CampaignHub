from datetime import date, datetime, timezone, timedelta
from decimal import Decimal, InvalidOperation
import re
from urllib.parse import urlsplit


class ValidationError(ValueError):
    pass


def today():
    return datetime.now(timezone(timedelta(hours=9))).date()


def text(data, name, label, limit, required=True):
    value = str(data.get(name, '')).strip()
    if required and not value:
        raise ValidationError(f'{label}을(를) 입력해 주세요.')
    if len(value) > limit:
        raise ValidationError(f'{label}은(는) {limit}자 이하로 입력해 주세요.')
    return value or None


def integer(data, name, label, minimum=0, maximum=2147483647):
    value = str(data.get(name, '')).strip()
    if not re.fullmatch(r'\d+', value) or not minimum <= int(value) <= maximum:
        raise ValidationError(f'{label}: {minimum:,}~{maximum:,} 사이 정수를 입력해 주세요.')
    return int(value)


def rate(data, name='commission_rate'):
    try:
        value = Decimal(str(data.get(name, '')))
        if not value.is_finite() or not 0 <= value <= 100 or value.as_tuple().exponent < -2:
            raise ValueError
        return value
    except (InvalidOperation, ValueError):
        raise ValidationError('수수료율은 0~100 사이, 소수점 두 자리까지 입력해 주세요.') from None


def day(data, name, required=True):
    value = str(data.get(name, '')).strip()
    if not value and not required:
        return None
    try:
        return date.fromisoformat(value)
    except ValueError:
        raise ValidationError('올바른 날짜를 입력해 주세요.') from None


def choice(data, name, values):
    value = data.get(name)
    if value not in values:
        raise ValidationError('올바른 상태 또는 유형을 선택해 주세요.')
    return value


def url(data):
    value = text(data, 'url', '콘텐츠 URL', 500, required=False)
    if value:
        try:
            parsed = urlsplit(value)
        except ValueError:
            raise ValidationError('올바른 콘텐츠 URL을 입력해 주세요.') from None
        if parsed.scheme not in ('http', 'https') or not parsed.hostname or parsed.username:
            raise ValidationError('콘텐츠 URL은 http 또는 https 주소를 입력해 주세요.')
    return value


def phone(data):
    raw = str(data.get('phone', '')).strip()
    if not re.fullmatch(r'[0-9+() -]+', raw):
        raise ValidationError('올바른 연락처를 입력해 주세요.')
    value = re.sub(r'[^0-9]', '', raw)
    if not 9 <= len(value) <= 15:
        raise ValidationError('연락처는 숫자 9~15자리로 입력해 주세요.')
    return value
