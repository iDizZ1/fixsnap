"""Основные таблицы FixSnap.

Идентификатор ревизии: 0001_domain
Предыдущая ревизия: нет
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0001_domain"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        'users',
        sa.Column('phone_e164', sa.String(length=16), nullable=False),
        sa.Column('phone_verified_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('full_name', sa.Text(), nullable=True),
        sa.Column('email', sa.Text(), nullable=True),
        sa.Column('deactivated_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column(
            'created_at',
            sa.DateTime(timezone=True),
            server_default=sa.text('now()'),
            nullable=False,
        ),
        sa.Column(
            'updated_at',
            sa.DateTime(timezone=True),
            server_default=sa.text('now()'),
            nullable=False,
        ),
        sa.CheckConstraint(
            "phone_e164 ~ '^[+][1-9][0-9]{1,14}$'",
            name=op.f('ck_users_phone_format'),
        ),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_users')),
        sa.UniqueConstraint('phone_e164', name=op.f('uq_users_phone_e164')),
    )
    op.create_table(
        'properties',
        sa.Column('manager_user_id', sa.Uuid(), nullable=False),
        sa.Column('city', sa.Text(), nullable=False),
        sa.Column('address_line', sa.Text(), nullable=False),
        sa.Column('area_m2', sa.Numeric(precision=8, scale=2), nullable=True),
        sa.Column('residential_room_count', sa.SmallInteger(), nullable=True),
        sa.Column('timezone', sa.Text(), nullable=False),
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column(
            'created_at',
            sa.DateTime(timezone=True),
            server_default=sa.text('now()'),
            nullable=False,
        ),
        sa.Column(
            'updated_at',
            sa.DateTime(timezone=True),
            server_default=sa.text('now()'),
            nullable=False,
        ),
        sa.CheckConstraint(
            "btrim(address_line) <> ''",
            name=op.f('ck_properties_address_not_blank'),
        ),
        sa.CheckConstraint("btrim(city) <> ''", name=op.f('ck_properties_city_not_blank')),
        sa.CheckConstraint("btrim(timezone) <> ''", name=op.f('ck_properties_timezone_not_blank')),
        sa.CheckConstraint('area_m2 > 0', name=op.f('ck_properties_positive_area')),
        sa.CheckConstraint(
            'residential_room_count >= 0',
            name=op.f('ck_properties_nonnegative_room_count'),
        ),
        sa.ForeignKeyConstraint(
            ['manager_user_id'],
            ['users.id'],
            name=op.f('fk_properties_manager_user_id_users'),
            ondelete='RESTRICT',
        ),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_properties')),
    )
    op.create_index(
        op.f('ix_properties_manager_user_id'),
        'properties',
        ['manager_user_id'],
        unique=False,
    )
    op.create_table(
        'contracts',
        sa.Column('property_id', sa.Uuid(), nullable=False),
        sa.Column('created_by_user_id', sa.Uuid(), nullable=False),
        sa.Column('starts_on', sa.Date(), nullable=True),
        sa.Column('ends_on', sa.Date(), nullable=True),
        sa.Column('deposit_minor', sa.BigInteger(), nullable=True),
        sa.Column('currency', sa.CHAR(length=3), server_default=sa.text("'RUB'"), nullable=False),
        sa.Column(
            'lifecycle_status',
            sa.Enum(
                'DRAFT',
                'ACTIVE',
                'CHECKOUT',
                'ARCHIVED',
                'CANCELLED',
                name='lifecycle_status',
                native_enum=False,
                create_constraint=True,
            ),
            server_default=sa.text("'DRAFT'"),
            nullable=False,
        ),
        sa.Column('archived_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column(
            'created_at',
            sa.DateTime(timezone=True),
            server_default=sa.text('now()'),
            nullable=False,
        ),
        sa.Column(
            'updated_at',
            sa.DateTime(timezone=True),
            server_default=sa.text('now()'),
            nullable=False,
        ),
        sa.CheckConstraint(
            "(lifecycle_status = 'ARCHIVED') = (archived_at IS NOT NULL)",
            name=op.f('ck_contracts_archive_timestamp'),
        ),
        sa.CheckConstraint("currency = 'RUB'", name=op.f('ck_contracts_currency_rub')),
        sa.CheckConstraint('deposit_minor >= 0', name=op.f('ck_contracts_nonnegative_deposit')),
        sa.CheckConstraint('ends_on > starts_on', name=op.f('ck_contracts_date_order')),
        sa.ForeignKeyConstraint(
            ['created_by_user_id'],
            ['users.id'],
            name=op.f('fk_contracts_created_by_user_id_users'),
            ondelete='RESTRICT',
        ),
        sa.ForeignKeyConstraint(
            ['property_id'],
            ['properties.id'],
            name=op.f('fk_contracts_property_id_properties'),
            ondelete='RESTRICT',
        ),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_contracts')),
    )
    op.create_index(
        op.f('ix_contracts_created_by_user_id'),
        'contracts',
        ['created_by_user_id'],
        unique=False,
    )
    op.create_index(
        'ix_contracts_property_created_at',
        'contracts',
        ['property_id', 'created_at'],
        unique=False,
    )
    op.create_index(
        'uq_properties_current_contract',
        'contracts',
        ['property_id'],
        unique=True,
        postgresql_where=sa.text("lifecycle_status IN ('ACTIVE', 'CHECKOUT')"),
    )
    op.create_table(
        'contract_participants',
        sa.Column('contract_id', sa.Uuid(), nullable=False),
        sa.Column('user_id', sa.Uuid(), nullable=False),
        sa.Column(
            'role',
            sa.Enum('OWNER', 'TENANT', name='role', native_enum=False, create_constraint=True),
            nullable=False,
        ),
        sa.Column(
            'joined_at',
            sa.DateTime(timezone=True),
            server_default=sa.text('now()'),
            nullable=False,
        ),
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ['contract_id'],
            ['contracts.id'],
            name=op.f('fk_contract_participants_contract_id_contracts'),
            ondelete='RESTRICT',
        ),
        sa.ForeignKeyConstraint(
            ['user_id'],
            ['users.id'],
            name=op.f('fk_contract_participants_user_id_users'),
            ondelete='RESTRICT',
        ),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_contract_participants')),
        sa.UniqueConstraint(
            'contract_id',
            'role',
            name=op.f('uq_contract_participants_contract_id_role'),
        ),
        sa.UniqueConstraint(
            'contract_id',
            'user_id',
            name=op.f('uq_contract_participants_contract_id_user_id'),
        ),
    )
    op.create_index(
        'ix_contract_participants_user_contract',
        'contract_participants',
        ['user_id', 'contract_id'],
        unique=False,
    )
    op.create_table(
        'inventories',
        sa.Column('contract_id', sa.Uuid(), nullable=False),
        sa.Column(
            'status',
            sa.Enum(
                'DRAFT',
                'IN_REVIEW',
                'LOCKED',
                name='status',
                native_enum=False,
                create_constraint=True,
            ),
            server_default=sa.text("'DRAFT'"),
            nullable=False,
        ),
        sa.Column('revision', sa.BigInteger(), server_default=sa.text('1'), nullable=False),
        sa.Column('locked_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column(
            'created_at',
            sa.DateTime(timezone=True),
            server_default=sa.text('now()'),
            nullable=False,
        ),
        sa.Column(
            'updated_at',
            sa.DateTime(timezone=True),
            server_default=sa.text('now()'),
            nullable=False,
        ),
        sa.CheckConstraint(
            "(status = 'LOCKED') = (locked_at IS NOT NULL)",
            name=op.f('ck_inventories_lock_timestamp'),
        ),
        sa.CheckConstraint('revision >= 1', name=op.f('ck_inventories_positive_revision')),
        sa.ForeignKeyConstraint(
            ['contract_id'],
            ['contracts.id'],
            name=op.f('fk_inventories_contract_id_contracts'),
            ondelete='RESTRICT',
        ),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_inventories')),
        sa.UniqueConstraint('contract_id', name=op.f('uq_inventories_contract_id')),
    )
    op.create_table(
        'inventory_rooms',
        sa.Column('inventory_id', sa.Uuid(), nullable=False),
        sa.Column('name', sa.Text(), nullable=False),
        sa.Column('kind', sa.Text(), nullable=True),
        sa.Column('sort_order', sa.Integer(), server_default=sa.text('0'), nullable=False),
        sa.Column('created_by_user_id', sa.Uuid(), nullable=False),
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column(
            'created_at',
            sa.DateTime(timezone=True),
            server_default=sa.text('now()'),
            nullable=False,
        ),
        sa.Column(
            'updated_at',
            sa.DateTime(timezone=True),
            server_default=sa.text('now()'),
            nullable=False,
        ),
        sa.CheckConstraint("btrim(name) <> ''", name=op.f('ck_inventory_rooms_name_not_blank')),
        sa.CheckConstraint(
            'sort_order >= 0',
            name=op.f('ck_inventory_rooms_nonnegative_sort_order'),
        ),
        sa.ForeignKeyConstraint(
            ['created_by_user_id'],
            ['users.id'],
            name=op.f('fk_inventory_rooms_created_by_user_id_users'),
            ondelete='RESTRICT',
        ),
        sa.ForeignKeyConstraint(
            ['inventory_id'],
            ['inventories.id'],
            name=op.f('fk_inventory_rooms_inventory_id_inventories'),
            ondelete='RESTRICT',
        ),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_inventory_rooms')),
        sa.UniqueConstraint('id', 'inventory_id', name=op.f('uq_inventory_rooms_id_inventory_id')),
    )
    op.create_index(
        op.f('ix_inventory_rooms_created_by_user_id'),
        'inventory_rooms',
        ['created_by_user_id'],
        unique=False,
    )
    op.create_index(
        'ix_inventory_rooms_inventory_order',
        'inventory_rooms',
        ['inventory_id', 'sort_order', 'id'],
        unique=False,
    )
    op.create_table(
        'inventory_items',
        sa.Column('inventory_id', sa.Uuid(), nullable=False),
        sa.Column('room_id', sa.Uuid(), nullable=False),
        sa.Column('name', sa.Text(), nullable=False),
        sa.Column('category', sa.Text(), nullable=True),
        sa.Column(
            'condition',
            sa.Enum(
                'EXCELLENT',
                'GOOD',
                'WORN',
                'DAMAGED',
                'NOT_WORKING',
                'MISSING',
                name='condition',
                native_enum=False,
                create_constraint=True,
            ),
            nullable=True,
        ),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('created_by_user_id', sa.Uuid(), nullable=False),
        sa.Column('sort_order', sa.Integer(), server_default=sa.text('0'), nullable=False),
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column(
            'created_at',
            sa.DateTime(timezone=True),
            server_default=sa.text('now()'),
            nullable=False,
        ),
        sa.Column(
            'updated_at',
            sa.DateTime(timezone=True),
            server_default=sa.text('now()'),
            nullable=False,
        ),
        sa.CheckConstraint("btrim(name) <> ''", name=op.f('ck_inventory_items_name_not_blank')),
        sa.CheckConstraint(
            'sort_order >= 0',
            name=op.f('ck_inventory_items_nonnegative_sort_order'),
        ),
        sa.ForeignKeyConstraint(
            ['created_by_user_id'],
            ['users.id'],
            name=op.f('fk_inventory_items_created_by_user_id_users'),
            ondelete='RESTRICT',
        ),
        sa.ForeignKeyConstraint(
            ['inventory_id'],
            ['inventories.id'],
            name=op.f('fk_inventory_items_inventory_id_inventories'),
            ondelete='RESTRICT',
        ),
        sa.ForeignKeyConstraint(
            ['room_id', 'inventory_id'],
            ['inventory_rooms.id', 'inventory_rooms.inventory_id'],
            name=op.f('fk_inventory_items_room_id_inventory_id_inventory_rooms'),
            ondelete='RESTRICT',
        ),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_inventory_items')),
    )
    op.create_index(
        op.f('ix_inventory_items_created_by_user_id'),
        'inventory_items',
        ['created_by_user_id'],
        unique=False,
    )
    op.create_index(
        op.f('ix_inventory_items_inventory_id'),
        'inventory_items',
        ['inventory_id'],
        unique=False,
    )
    op.create_index(
        'ix_inventory_items_room_order',
        'inventory_items',
        ['room_id', 'sort_order', 'id'],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index('ix_inventory_items_room_order', table_name='inventory_items')
    op.drop_index(op.f('ix_inventory_items_inventory_id'), table_name='inventory_items')
    op.drop_index(op.f('ix_inventory_items_created_by_user_id'), table_name='inventory_items')
    op.drop_table('inventory_items')
    op.drop_index('ix_inventory_rooms_inventory_order', table_name='inventory_rooms')
    op.drop_index(op.f('ix_inventory_rooms_created_by_user_id'), table_name='inventory_rooms')
    op.drop_table('inventory_rooms')
    op.drop_table('inventories')
    op.drop_index('ix_contract_participants_user_contract', table_name='contract_participants')
    op.drop_table('contract_participants')
    op.drop_index(
        'uq_properties_current_contract',
        table_name='contracts',
        postgresql_where=sa.text("lifecycle_status IN ('ACTIVE', 'CHECKOUT')"),
    )
    op.drop_index('ix_contracts_property_created_at', table_name='contracts')
    op.drop_index(op.f('ix_contracts_created_by_user_id'), table_name='contracts')
    op.drop_table('contracts')
    op.drop_index(op.f('ix_properties_manager_user_id'), table_name='properties')
    op.drop_table('properties')
    op.drop_table('users')
