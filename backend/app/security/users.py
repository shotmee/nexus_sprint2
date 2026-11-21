"""Пользователи стенда и ключ подписи.

    python -m app.security.users add jury              # спросит пароль дважды
    python -m app.security.users add jury --generate   # придумает пароль сам и покажет его один раз
    python -m app.security.users secret                # AUTH_SECRET

Выводит строку для .env. Пароль никуда не записывается; в .env попадает только хэш scrypt.
Несколько пользователей — через запятую: SITE_USERS=jury=scrypt:...,team=scrypt:...
"""
import argparse
import getpass
import secrets
import sys

from app.security.auth import USERNAME_RE, hash_password

MIN_PASSWORD = 12


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m app.security.users", description=__doc__.split("\n")[0])
    sub = parser.add_subparsers(dest="cmd", required=True)
    add = sub.add_parser("add", help="хэш пароля для SITE_USERS")
    add.add_argument("username")
    add.add_argument("--generate", action="store_true", help="сгенерировать стойкий пароль")
    sub.add_parser("secret", help="случайный AUTH_SECRET")
    args = parser.parse_args(argv)

    if args.cmd == "secret":
        print(f"AUTH_SECRET={secrets.token_urlsafe(48)}")
        return 0

    username = args.username.strip().lower()
    if not USERNAME_RE.match(username):
        print("Логин: 1–32 символа, латиница в нижнем регистре, цифры, «_», «.», «-»", file=sys.stderr)
        return 2
    if args.generate:
        password = secrets.token_urlsafe(15)
        print(f"Пароль для «{username}» (сохраните, больше он не покажется): {password}", file=sys.stderr)
    else:
        password = getpass.getpass(f"Пароль для «{username}»: ")
        if password != getpass.getpass("Ещё раз: "):
            print("Пароли не совпадают", file=sys.stderr)
            return 2
        if len(password) < MIN_PASSWORD:
            print(f"Пароль короче {MIN_PASSWORD} символов — возьмите длиннее или --generate", file=sys.stderr)
            return 2
    print(f"{username}={hash_password(password)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
