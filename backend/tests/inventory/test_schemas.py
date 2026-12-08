from uuid import uuid4

import pytest
from pydantic import ValidationError

from app.modules.inventory.enums import ItemCondition
from app.modules.inventory.schemas import (
    MAX_REVISION,
    MAX_SORT_ORDER,
    ItemCreate,
    ItemUpdate,
    OrderUpdate,
    RoomCreate,
    RoomUpdate,
)


@pytest.mark.parametrize("schema", [RoomCreate, ItemCreate])
def test_create_defaults_and_normalization(schema):
    data = schema(expected_revision=1, name="  Кухня  ")
    assert data.name == "Кухня"
    assert data.sort_order == 0
    assert data.expected_revision == 1
    if isinstance(data, ItemCreate):
        assert data.condition is data.category is data.description is None
    else:
        assert data.kind is None


@pytest.mark.parametrize("schema", [RoomCreate, ItemCreate])
@pytest.mark.parametrize("name", ["", "  ", "x" * 201, "a\x00b", "a\nb", "a\ud800b", None, 1])
def test_invalid_names(schema, name):
    with pytest.raises(ValidationError):
        schema(expected_revision=1, name=name)


@pytest.mark.parametrize("revision", [0, -1, True, 1.0, "1", None, MAX_REVISION + 1])
def test_invalid_revision(revision):
    with pytest.raises(ValidationError):
        RoomCreate(expected_revision=revision, name="Комната")


@pytest.mark.parametrize("order", [-1, True, 1.5, "1", None, MAX_SORT_ORDER + 1])
def test_invalid_order(order):
    with pytest.raises(ValidationError):
        ItemCreate(expected_revision=1, name="Стол", sort_order=order)


def test_integer_boundaries():
    data = RoomCreate(expected_revision=MAX_REVISION, name="x" * 200, sort_order=MAX_SORT_ORDER)
    assert data.expected_revision == MAX_REVISION and data.sort_order == MAX_SORT_ORDER


@pytest.mark.parametrize("schema", [RoomCreate, ItemCreate, RoomUpdate, ItemUpdate])
@pytest.mark.parametrize("field", ["id", "inventory_id", "room_id", "created_by_user_id", "status"])
def test_forbid_server_fields(schema, field):
    with pytest.raises(ValidationError):
        schema(**{"expected_revision": 1, "name": "Тест", field: str(uuid4())})


@pytest.mark.parametrize("schema", [RoomUpdate, ItemUpdate])
@pytest.mark.parametrize("body", [{}, {"name": None}, {"sort_order": None}, {"name": " "}])
def test_invalid_patch(schema, body):
    with pytest.raises(ValidationError):
        schema(expected_revision=1, **body)


def test_patch_preserves_omissions_and_clears_nullable_fields():
    room = RoomUpdate(expected_revision=2, kind=None)
    item = ItemUpdate(expected_revision=2, category=None, condition=None, description=None)
    assert room.model_dump(exclude_unset=True, exclude={"expected_revision"}) == {"kind": None}
    assert item.model_dump(exclude_unset=True, exclude={"expected_revision"}) == {
        "category": None, "condition": None, "description": None,
    }


@pytest.mark.parametrize("condition", list(ItemCondition))
def test_conditions(condition):
    assert ItemUpdate(expected_revision=1, condition=condition.value).condition == condition


@pytest.mark.parametrize("body", [
    {"condition": "UNKNOWN"}, {"category": "a\x00b"}, {"category": "x" * 101},
    {"description": "a\x00b"}, {"description": "x" * 4001}, {"description": " "},
])
def test_invalid_optional_item_fields(body):
    with pytest.raises(ValidationError):
        ItemCreate(expected_revision=1, name="Стол", **body)


def test_description_supports_multiline_text():
    assert ItemUpdate(expected_revision=1, description="  а\nб  ").description == "а\nб"


def test_order_schema_accepts_unique_ids_and_empty_list():
    first, second = uuid4(), uuid4()
    assert OrderUpdate(expected_revision=1, ordered_ids=[str(first), second]).ordered_ids == [
        first, second,
    ]
    assert OrderUpdate(expected_revision=1, ordered_ids=[]).ordered_ids == []


@pytest.mark.parametrize("ids", [["invalid"], [None], [str(uuid4())] * 2, None])
def test_invalid_order_ids(ids):
    with pytest.raises(ValidationError):
        OrderUpdate(expected_revision=1, ordered_ids=ids)


@pytest.mark.parametrize("schema,body", [
    (RoomCreate, {"name": "Комната"}), (ItemCreate, {"name": "Стол"}),
    (RoomUpdate, {"name": "Комната"}), (ItemUpdate, {"name": "Стол"}),
    (OrderUpdate, {"ordered_ids": []}),
])
def test_revision_is_required(schema, body):
    with pytest.raises(ValidationError):
        schema(**body)
