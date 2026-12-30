"""Create a key pair for signing in to Snowflake.

    python scripts/generate_key.py               for the pipeline
    python scripts/generate_key.py fha_reader    for Power BI

The private key is saved outside the repository and never printed.
The public key is printed, ready to paste into the matching script in snowflake/.
"""

import os
import sys
from pathlib import Path

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

KEY_FOLDER = Path.home() / ".snowflake" / "keys"
USERS = ["fha_pipeline", "fha_reader"]


def main() -> None:
    user = sys.argv[1] if len(sys.argv) > 1 else USERS[0]
    if user not in USERS:
        raise SystemExit(f"Unknown user {user!r}. Choose one of: {', '.join(USERS)}")
    key_path = KEY_FOLDER / f"{user}.p8"
    if key_path.exists():
        raise SystemExit(f"{key_path} already exists; not overwriting it.")

    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    private_pem = key.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption(),
    )
    public_pem = key.public_key().public_bytes(
        serialization.Encoding.PEM,
        serialization.PublicFormat.SubjectPublicKeyInfo,
    )

    key_path.parent.mkdir(parents=True, exist_ok=True)
    descriptor = os.open(key_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, "wb") as file:
        file.write(private_pem)

    public_key = "".join(public_pem.decode().splitlines()[1:-1])
    print(f"Private key saved to: {key_path.as_posix()}\n")
    print(f"Public key for {user}:\n{public_key}")


if __name__ == "__main__":
    main()
