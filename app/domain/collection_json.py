"""Unambiguous bounded JSON parsing and exact, deterministic receipt hashing.

Object keys are sorted; arrays and text are untouched. Decimal values retain
exact digits without IEEE-754 rounding. Integer and decimal JSON tokens remain
distinct because the input contract validates integer-only fields strictly.
Equivalent decimal notation (1.0/1e0) has one representation, distinct from 1.
"""
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
import hashlib
import json

MAX_UPLOAD_BYTES = 2 * 1024 * 1024
MAX_DEPTH = 48
MAX_NODES = 50000
MAX_TEXT_LENGTH = 65536


class CollectionJSONError(ValueError):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code


def canonical_json(value):
    count = 0
    def encode(item, depth=0):
        nonlocal count
        count += 1
        if depth > MAX_DEPTH or count > MAX_NODES:
            raise CollectionJSONError('JSON_LIMIT', 'JSON nesting or item limit exceeded.')
        if item is None: return 'null'
        if type(item) is bool: return 'true' if item else 'false'
        if type(item) is str:
            if '\x00' in item:
                raise CollectionJSONError('UNSUPPORTED_TEXT', 'JSON text contains a codepoint unsupported by the receipt store.')
            if len(item) > MAX_TEXT_LENGTH:
                raise CollectionJSONError('JSON_LIMIT', 'A JSON text field is too large.')
            try: item.encode('utf-8')
            except UnicodeError: raise CollectionJSONError('INVALID_UNICODE', 'JSON contains invalid Unicode.') from None
            return json.dumps(item, ensure_ascii=False)
        if type(item) is int:
            if len(str(abs(item))) > 256:
                raise CollectionJSONError('JSON_LIMIT', 'A JSON number exceeds the supported precision.')
            return str(item)
        if isinstance(item, Decimal):
            if not item.is_finite():
                raise CollectionJSONError('NON_FINITE', 'Non-finite JSON numbers are not allowed.')
            sign, digits, exponent = item.as_tuple()
            if len(digits) > 256 or abs(exponent) > 300:
                raise CollectionJSONError('JSON_LIMIT', 'A JSON number exceeds the supported precision or exponent.')
            coefficient = ''.join(str(digit) for digit in digits)
            # PostgreSQL JSONB numeric does not retain a negative-zero sign.
            # Keep decimal zero distinct from integer zero, with a stable hash
            # recomputable from the exact JSONB text returned by the repository.
            if not any(digits): return '0.0'
            while coefficient.endswith('0'):
                coefficient = coefficient[:-1]; exponent += 1
            prefix = '-' if sign else ''
            if exponent >= 0:
                # Fixed output ends in .0 to retain the decimal token type.
                # Its trailing fractional zero also counts toward the 256-digit
                # Decimal limit on reparse. Reject before expansion, not after
                # accepting a value whose own JSONB/canonical output is invalid.
                if len(coefficient) + exponent + 1 > 256:
                    raise CollectionJSONError('JSON_LIMIT', 'A JSON number exceeds the supported precision or exponent.')
                return prefix + coefficient + ('0' * exponent) + '.0'
            return prefix + coefficient + 'e' + str(exponent)
        if isinstance(item, list):
            return '[' + ','.join(encode(child, depth + 1) for child in item) + ']'
        if isinstance(item, dict):
            if any(type(key) is not str for key in item):
                raise CollectionJSONError('INVALID_JSON_TYPE', 'JSON object keys must be text.')
            return '{' + ','.join(encode(key, depth + 1) + ':' + encode(item[key], depth + 1) for key in sorted(item)) + '}'
        raise CollectionJSONError('INVALID_JSON_TYPE', 'Only JSON values are supported.')
    return encode(value)


def content_hash(canonical_text):
    return hashlib.sha256(canonical_text.encode('utf-8')).hexdigest()


@dataclass(frozen=True)
class ParsedCollection:
    value: object = None
    canonical_text: str | None = None
    digest: str | None = None
    errors: tuple = ()


def parse_report(raw):
    """Never return partial identities from ambiguous/malformed JSON or raw fragments."""
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise CollectionJSONError('DUPLICATE_KEY', 'Repeated JSON object keys are not allowed.')
            result[key] = value
        return result
    def non_finite(value):
        raise CollectionJSONError('NON_FINITE', 'Non-finite JSON numbers are not allowed.')
    def decimal_number(token):
        try:
            return Decimal(token)
        except InvalidOperation:
            # Conversion itself can fail before canonical_json sees an extreme
            # exponent. This is an input-limit error, never a partial document.
            raise CollectionJSONError('JSON_LIMIT', 'A JSON number exceeds the supported precision or exponent.') from None
    try:
        if isinstance(raw, bytes):
            if len(raw) > MAX_UPLOAD_BYTES:
                raise CollectionJSONError('UPLOAD_LIMIT', 'JSON exceeds the 2 MiB upload limit.')
            raw = raw.decode('utf-8-sig')
        elif isinstance(raw, str):
            if len(raw.encode('utf-8')) > MAX_UPLOAD_BYTES:
                raise CollectionJSONError('UPLOAD_LIMIT', 'JSON exceeds the 2 MiB upload limit.')
            raw = raw.removeprefix('\ufeff')
        else:
            raise CollectionJSONError('INVALID_INPUT', 'Provide UTF-8 JSON bytes or text.')
        value = json.loads(raw, object_pairs_hook=pairs, parse_float=decimal_number, parse_constant=non_finite)
        canonical = canonical_json(value)
        return ParsedCollection(value, canonical, content_hash(canonical))
    except CollectionJSONError as error:
        return ParsedCollection(errors=({'campo': None, 'codigo': error.code, 'mensagem': str(error)},))
    except UnicodeError:
        return ParsedCollection(errors=({'campo': None, 'codigo': 'INVALID_UTF8', 'mensagem': 'JSON must contain valid UTF-8 text.'},))
    except (ValueError, RecursionError):
        return ParsedCollection(errors=({'campo': None, 'codigo': 'INVALID_JSON', 'mensagem': 'The file cannot be interpreted as one unambiguous JSON document.'},))
