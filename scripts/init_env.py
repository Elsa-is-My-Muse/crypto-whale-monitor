"""Create local-only secrets without printing credentials or overwriting .env."""

import secrets
from pathlib import Path


def main():
    root = Path(__file__).resolve().parents[1]
    target = root / ".env"
    if target.exists():
        print(".env already exists; preserved unchanged.")
        return
    content = (root / ".env.example").read_text(encoding="utf-8")
    content = content.replace(
        "ADMIN_API_TOKEN=\n", "ADMIN_API_TOKEN=" + secrets.token_urlsafe(36) + "\n"
    )
    content = content.replace(
        "POSTGRES_PASSWORD=\n", "POSTGRES_PASSWORD=" + secrets.token_hex(24) + "\n"
    )
    with target.open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(content)
    try:
        target.chmod(0o600)
    except OSError:
        pass
    print(
        "Created .env with random local credentials. Edit it to configure your provider and bot."
    )
    print(
        "Use ADMIN_API_TOKEN from that local file to sign in. Never commit or share .env."
    )


if __name__ == "__main__":
    main()
