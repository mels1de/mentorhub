from typing import Annotated

from fastapi import Depends, Request

from app.integrations.ports import ObjectStorage


def get_object_storage(request: Request) -> ObjectStorage:
    storage: ObjectStorage = request.app.state.storage
    return storage


ObjectStorageDep = Annotated[ObjectStorage, Depends(get_object_storage)]
