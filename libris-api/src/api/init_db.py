"""Inicializa as tabelas existentes; não substitui migrações de esquema."""

from api.cataloging.works import models as work_models  # noqa: F401
from api.cataloging.workspaces import models as workspace_models  # noqa: F401
from api.cataloging.profiles import models as profile_models  # noqa: F401
from api.database import Base, engine


def main() -> None:
    Base.metadata.create_all(engine)


if __name__ == "__main__":
    main()
