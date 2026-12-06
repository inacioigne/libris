from api.cataloging.works import models as work_models  # noqa: F401
from alembic import context

from api.cataloging.profiles import models as profile_models  # noqa: F401
from api.cataloging.workspaces import models as workspace_models  # noqa: F401
from api.cataloging.vocabularies import models as vocabulary_models  # noqa: F401
from api.database import Base, engine

target_metadata = Base.metadata

with engine.connect() as connection:
    context.configure(connection=connection, target_metadata=target_metadata)
    with context.begin_transaction():
        context.run_migrations()
