from sqlalchemy.orm import Query

class SoftDeleteQuery(Query):
    _include_deleted = False

    def __init__(self, entities, *args, **kwargs):
        super().__init__(entities, *args, **kwargs)
        # Apply the global filter to use "deleted_at" by default for all queries
        for entity_ in entities:
            entity = entity_.entity if hasattr(entity_, "entity") else entity_
            if hasattr(entity, "deleted_at"):
                self._primary_entity = entity_
                self = self.filter(entity.deleted_at.is_(None))
    
    def with_deleted(self):
        # Clone the current query object
        clone = self.__class__(self._entities, session=self.session)
        clone._include_deleted = True

        # Remove the global filter by not applying it
        for entity_ in self._entities:
            entity = entity_.entity if hasattr(entity_, "entity") else entity_
            if hasattr(entity, "deleted_at"):
                clone._primary_entity = entity_
                # No need to apply the filter here as we want to include deleted records
        
        return clone
    