from uuid import uuid4

import pytest

from app.modules.documents.exceptions import Unsigned
from app.modules.documents.sources import manifest


def test_prepared_is_not_a_source():
    from app.modules.acts.models import ActRevision

    with pytest.raises(Unsigned):
        manifest(None, ActRevision(state="PREPARED", snapshot={}), None, uuid4(), None, "")
