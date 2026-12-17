from alembic import context
from sqlalchemy.engine import Connection

from api.cataloging.schema import models as profile_models  # noqa: F401
from api.cataloging.authorities import models as authority_models  # noqa: F401
from api.cataloging.vocabularies import models as vocabulary_models  # noqa: F401
from api.cataloging.works import models as work_models  # noqa: F401
from api.cataloging.workspaces import models as workspace_models  # noqa: F401
from api.database import Base, engine
from api.users import models as user_models  # noqa: F401

target_metadata = Base.metadata


def run_migrations(connection: Connection) -> None:
    context.configure(connection=connection, target_metadata=target_metadata)
    with context.begin_transaction():
        context.run_migrations()


# Os testes podem fornecer uma conexão com transação e esquema isolados.
connection = context.config.attributes.get("connection")
if connection is None:
    with engine.connect() as connection:
        run_migrations(connection)
else:
    run_migrations(connection)
