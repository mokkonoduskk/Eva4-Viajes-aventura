def _bcrypt():
    try:
        import bcrypt
    except ImportError as exc:
        raise RuntimeError(
            "pip install -r requirements.txt"
        ) from exc
    return bcrypt


def hashear_password(password):
    if len(password.encode("utf-8")) > 72:
        raise ValueError("La contraseña supera el límite de bcrypt.")
    bcrypt = _bcrypt()
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verificar_password(password, password_hash):
    bcrypt = _bcrypt()
    try:
        if len(password.encode("utf-8")) > 72:
            return False
        return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))
    except ValueError:
        return False
