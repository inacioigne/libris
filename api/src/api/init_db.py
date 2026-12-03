"""Inicializa as tabelas existentes; não substitui migrações de esquema."""

from api.database import engine
from api.models import Base


def main() -> None:
    Base.metadata.create_all(engine)


if __name__ == "__main__":
    main()
