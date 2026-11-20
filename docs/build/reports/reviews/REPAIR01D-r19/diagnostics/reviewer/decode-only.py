def _decoded_password(text: str) -> str:
    from engine.foundation.fund02 import CodecError, parse

    if len(text) > MAX_ESCAPED_LENGTH or not text.isascii() or text.strip() != text:
        raise PasswordEntryError()
    try:
        value = parse(text.encode("ascii"))
    except CodecError:
        raise PasswordEntryError() from None
    if not isinstance(value, str) or not passwords.MIN_LENGTH <= len(value) <= passwords.MAX_LENGTH:
        raise PasswordEntryError()
    return value.replace("\r\n", "\n")
