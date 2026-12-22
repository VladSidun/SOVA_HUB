from hashlib import sha256
from secrets import token_urlsafe

from argon2 import PasswordHasher
from argon2.exceptions import VerificationError

passwords = PasswordHasher()
dummy_hash = passwords.hash(token_urlsafe(32))


def verifies(password_hash: str, password: str) -> bool:
    try:
        return passwords.verify(password_hash, password)
    except VerificationError:
        return False


def token_digest(token: str) -> str:
    return sha256(token.encode()).hexdigest()
