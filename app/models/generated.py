from typing import Optional
import datetime
import uuid

from sqlalchemy import Boolean, DateTime, ForeignKeyConstraint, Index, Integer, LargeBinary, PrimaryKeyConstraint, Text, UniqueConstraint, Uuid, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

class Base(DeclarativeBase):
    pass


class Activities(Base):
    __tablename__ = 'activities'
    __table_args__ = (
        PrimaryKeyConstraint('id', name='activities_pkey'),
    )

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    created_at: Mapped[datetime.datetime] = mapped_column(DateTime(True), nullable=False, server_default=text('CURRENT_TIMESTAMP'))
    updated_at: Mapped[datetime.datetime] = mapped_column(DateTime(True), nullable=False, server_default=text('CURRENT_TIMESTAMP'))
    definition: Mapped[Optional[dict]] = mapped_column(JSONB)


class ActivityProfile(Base):
    __tablename__ = 'activity_profile'
    __table_args__ = (
        PrimaryKeyConstraint('activity_id', 'profile_id', name='activity_profile_pkey'),
    )

    activity_id: Mapped[str] = mapped_column(Text, primary_key=True)
    profile_id: Mapped[str] = mapped_column(Text, primary_key=True)
    content: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)
    content_type: Mapped[str] = mapped_column(Text, nullable=False)
    etag: Mapped[str] = mapped_column(Text, nullable=False)
    updated_at: Mapped[datetime.datetime] = mapped_column(DateTime(True), nullable=False, server_default=text('CURRENT_TIMESTAMP'))


class Agents(Base):
    __tablename__ = 'agents'
    __table_args__ = (
        PrimaryKeyConstraint('id', name='agents_pkey'),
        UniqueConstraint('ifi_type', 'ifi_value', name='agents_ifi_unique'),
        Index('agents_ifi_idx', 'ifi_type', 'ifi_value')
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    ifi_type: Mapped[str] = mapped_column(Text, nullable=False)
    ifi_value: Mapped[str] = mapped_column(Text, nullable=False)
    agent_data: Mapped[dict] = mapped_column(JSONB, nullable=False)
    created_at: Mapped[datetime.datetime] = mapped_column(DateTime(True), nullable=False, server_default=text('CURRENT_TIMESTAMP'))

    activity_state: Mapped[list['ActivityState']] = relationship('ActivityState', back_populates='agent')
    agent_profile: Mapped[list['AgentProfile']] = relationship('AgentProfile', back_populates='agent')


class Attachments(Base):
    __tablename__ = 'attachments'
    __table_args__ = (
        PrimaryKeyConstraint('sha2', name='attachments_pkey'),
    )

    sha2: Mapped[str] = mapped_column(Text, primary_key=True)
    content: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)
    content_type: Mapped[str] = mapped_column(Text, nullable=False)
    length: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime.datetime] = mapped_column(DateTime(True), nullable=False, server_default=text('CURRENT_TIMESTAMP'))


class Icons(Base):
    __tablename__ = 'icons'
    __table_args__ = (
        PrimaryKeyConstraint('id', name='icons_pkey'),
        UniqueConstraint('name', name='icons_name_unique')
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    svg: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime.datetime] = mapped_column(DateTime(True), nullable=False, server_default=text('CURRENT_TIMESTAMP'))
    updated_at: Mapped[datetime.datetime] = mapped_column(DateTime(True), nullable=False, server_default=text('CURRENT_TIMESTAMP'))
    category: Mapped[Optional[str]] = mapped_column(Text)


class MenuGroups(Base):
    __tablename__ = 'menu_groups'
    __table_args__ = (
        PrimaryKeyConstraint('id', name='menu_groups_pkey'),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text('0'))
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text('true'))
    created_at: Mapped[datetime.datetime] = mapped_column(DateTime(True), nullable=False, server_default=text('CURRENT_TIMESTAMP'))
    updated_at: Mapped[datetime.datetime] = mapped_column(DateTime(True), nullable=False, server_default=text('CURRENT_TIMESTAMP'))
    icon: Mapped[Optional[str]] = mapped_column(Text)

    menu_items: Mapped[list['MenuItems']] = relationship('MenuItems', back_populates='group')


class Roles(Base):
    __tablename__ = 'roles'
    __table_args__ = (
        PrimaryKeyConstraint('id', name='roles_pkey'),
        UniqueConstraint('name', name='roles_name_key')
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text)


class Statements(Base):
    __tablename__ = 'statements'
    __table_args__ = (
        PrimaryKeyConstraint('id', name='statements_pkey'),
        Index('statements_actor_idx', 'actor'),
        Index('statements_hash_idx', 'hash'),
        Index('statements_object_idx', 'object'),
        Index('statements_stored_idx', 'stored'),
        Index('statements_timestamp_idx', 'timestamp'),
        Index('statements_verb_idx', 'verb')
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True)
    statement: Mapped[dict] = mapped_column(JSONB, nullable=False)
    actor: Mapped[dict] = mapped_column(JSONB, nullable=False)
    verb: Mapped[dict] = mapped_column(JSONB, nullable=False)
    object: Mapped[dict] = mapped_column(JSONB, nullable=False)
    timestamp: Mapped[datetime.datetime] = mapped_column(DateTime(True), nullable=False)
    stored: Mapped[datetime.datetime] = mapped_column(DateTime(True), nullable=False, server_default=text('CURRENT_TIMESTAMP'))
    voided: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text('false'))
    hash: Mapped[str] = mapped_column(Text, nullable=False)


class Users(Base):
    __tablename__ = 'users'
    __table_args__ = (
        PrimaryKeyConstraint('id', name='users_pkey'),
        UniqueConstraint('email', name='users_email_unique')
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, server_default=text('gen_random_uuid()'))
    email: Mapped[str] = mapped_column(Text, nullable=False)
    hashed_password: Mapped[str] = mapped_column(Text, nullable=False)
    role: Mapped[str] = mapped_column(Text, nullable=False, server_default=text("'user'::text"))
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text('true'))
    created_at: Mapped[datetime.datetime] = mapped_column(DateTime(True), nullable=False, server_default=text('CURRENT_TIMESTAMP'))
    updated_at: Mapped[datetime.datetime] = mapped_column(DateTime(True), nullable=False, server_default=text('CURRENT_TIMESTAMP'))

    clients: Mapped[list['Clients']] = relationship('Clients', back_populates='user')
    conversations: Mapped[list['Conversations']] = relationship('Conversations', back_populates='user')


class ActivityState(Base):
    __tablename__ = 'activity_state'
    __table_args__ = (
        ForeignKeyConstraint(['agent_id'], ['agents.id'], name='activity_state_agent_id_fkey'),
        PrimaryKeyConstraint('activity_id', 'agent_id', 'state_id', name='activity_state_pkey'),
        Index('activity_state_registration_idx', 'registration')
    )

    activity_id: Mapped[str] = mapped_column(Text, primary_key=True)
    agent_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    state_id: Mapped[str] = mapped_column(Text, primary_key=True)
    content: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)
    content_type: Mapped[str] = mapped_column(Text, nullable=False)
    etag: Mapped[str] = mapped_column(Text, nullable=False)
    updated_at: Mapped[datetime.datetime] = mapped_column(DateTime(True), nullable=False, server_default=text('CURRENT_TIMESTAMP'))
    registration: Mapped[Optional[uuid.UUID]] = mapped_column(Uuid)

    agent: Mapped['Agents'] = relationship('Agents', back_populates='activity_state')


class AgentProfile(Base):
    __tablename__ = 'agent_profile'
    __table_args__ = (
        ForeignKeyConstraint(['agent_id'], ['agents.id'], name='agent_profile_agent_id_fkey'),
        PrimaryKeyConstraint('agent_id', 'profile_id', name='agent_profile_pkey')
    )

    agent_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    profile_id: Mapped[str] = mapped_column(Text, primary_key=True)
    content: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)
    content_type: Mapped[str] = mapped_column(Text, nullable=False)
    etag: Mapped[str] = mapped_column(Text, nullable=False)
    updated_at: Mapped[datetime.datetime] = mapped_column(DateTime(True), nullable=False, server_default=text('CURRENT_TIMESTAMP'))

    agent: Mapped['Agents'] = relationship('Agents', back_populates='agent_profile')


class Clients(Base):
    __tablename__ = 'clients'
    __table_args__ = (
        ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE', name='clients_user_id_fkey'),
        PrimaryKeyConstraint('id', name='clients_pkey'),
        UniqueConstraint('api_key', name='clients_api_key_unique'),
        Index('clients_user_id_idx', 'user_id')
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    api_key: Mapped[str] = mapped_column(Text, nullable=False)
    api_secret: Mapped[str] = mapped_column(Text, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text('true'))
    created_at: Mapped[datetime.datetime] = mapped_column(DateTime(True), nullable=False, server_default=text('CURRENT_TIMESTAMP'))
    updated_at: Mapped[datetime.datetime] = mapped_column(DateTime(True), nullable=False, server_default=text('CURRENT_TIMESTAMP'))
    authority_name: Mapped[Optional[str]] = mapped_column(Text)
    authority_homepage: Mapped[Optional[str]] = mapped_column(Text)

    user: Mapped['Users'] = relationship('Users', back_populates='clients')


class MenuItems(Base):
    __tablename__ = 'menu_items'
    __table_args__ = (
        ForeignKeyConstraint(['group_id'], ['menu_groups.id'], ondelete='CASCADE', name='menu_items_group_id_fkey'),
        PrimaryKeyConstraint('id', name='menu_items_pkey'),
        Index('menu_items_group_id_idx', 'group_id')
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    group_id: Mapped[int] = mapped_column(Integer, nullable=False)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    url: Mapped[str] = mapped_column(Text, nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text('0'))
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text('true'))
    created_at: Mapped[datetime.datetime] = mapped_column(DateTime(True), nullable=False, server_default=text('CURRENT_TIMESTAMP'))
    updated_at: Mapped[datetime.datetime] = mapped_column(DateTime(True), nullable=False, server_default=text('CURRENT_TIMESTAMP'))
    icon: Mapped[Optional[str]] = mapped_column(Text)

    group: Mapped['MenuGroups'] = relationship('MenuGroups', back_populates='menu_items')
    role_menu_permissions: Mapped[list['RoleMenuPermissions']] = relationship('RoleMenuPermissions', back_populates='menu_item')


class RoleMenuPermissions(Base):
    __tablename__ = 'role_menu_permissions'
    __table_args__ = (
        ForeignKeyConstraint(['menu_item_id'], ['menu_items.id'], ondelete='CASCADE', name='role_menu_permissions_menu_item_id_fkey'),
        PrimaryKeyConstraint('role', 'menu_item_id', name='role_menu_permissions_pkey'),
        Index('role_menu_permissions_role_idx', 'role')
    )

    role: Mapped[str] = mapped_column(Text, primary_key=True)
    menu_item_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    created_at: Mapped[datetime.datetime] = mapped_column(DateTime(True), nullable=False, server_default=text('CURRENT_TIMESTAMP'))

    menu_item: Mapped['MenuItems'] = relationship('MenuItems', back_populates='role_menu_permissions')


class Conversations(Base):
    __tablename__ = 'conversations'
    __table_args__ = (
        ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE', name='conversations_user_id_fkey'),
        PrimaryKeyConstraint('id', name='conversations_pkey'),
        Index('idx_conversations_user_id', 'user_id'),
        Index('idx_conversations_updated_at', 'updated_at')
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, server_default=text('gen_random_uuid()'))
    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False)
    title: Mapped[str] = mapped_column(Text, nullable=False, server_default=text("'새 대화'"))
    created_at: Mapped[datetime.datetime] = mapped_column(DateTime(True), nullable=False, server_default=text('CURRENT_TIMESTAMP'))
    updated_at: Mapped[datetime.datetime] = mapped_column(DateTime(True), nullable=False, server_default=text('CURRENT_TIMESTAMP'))

    user: Mapped['Users'] = relationship('Users', back_populates='conversations')
    messages: Mapped[list['Messages']] = relationship('Messages', back_populates='conversation')


class Messages(Base):
    __tablename__ = 'messages'
    __table_args__ = (
        ForeignKeyConstraint(['conversation_id'], ['conversations.id'], ondelete='CASCADE', name='messages_conversation_id_fkey'),
        PrimaryKeyConstraint('id', name='messages_pkey'),
        Index('idx_messages_conversation_id', 'conversation_id')
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, server_default=text('gen_random_uuid()'))
    conversation_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False)
    role: Mapped[str] = mapped_column(Text, nullable=False)  # CHECK constraint는 마이그레이션에서 추가
    content: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime.datetime] = mapped_column(DateTime(True), nullable=False, server_default=text('CURRENT_TIMESTAMP'))

    conversation: Mapped['Conversations'] = relationship('Conversations', back_populates='messages')
