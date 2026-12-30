"""Create the key pair the pipeline uses to sign in to Snowflake.

The private key is saved outside the repository and never printed.
The public key is printed, ready to paste into snowflake/setup.sql.
"""

import os
from pathlib import Path

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

KEY_PATH = Path.home() / ".snowflake" / "keys" / "fha_pipeline.p8"


def main() -> None:
    if KEY_PATH.exists():
        raise SystemExit(f"{KEY_PATH} already exists; not overwriting it.")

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

    KEY_PATH.parent.mkdir(parents=True, exist_ok=True)
    descriptor = os.open(KEY_PATH, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, "wb") as file:
        file.write(private_pem)

    public_key = "".join(public_pem.decode().splitlines()[1:-1])
    print(f"SNOWFLAKE_PRIVATE_KEY_PATH={KEY_PATH.as_posix()}\n")
    print(f"Public key for snowflake/setup.sql:\n{public_key}")


if __name__ == "__main__":
    main()
