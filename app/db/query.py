from sqlalchemy.orm import Query

class SoftDeleteQuery(Query):
    def __init__(self, entities, *args, **kwargs):
        super().__init__(entities, *args, **kwargs)
        # Apply the global filter to use "deleted_at" by default for all queries
        for entity_ in entities:
            entity = entity_.entity if hasattr(entity_, "entity") else entity_
            if hasattr(entity, "deleted_at"):
                self._primary_entity = entity_
                self = self.filter(entity.deleted_at.is_(None))
        