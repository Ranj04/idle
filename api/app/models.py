import uuid
from datetime import datetime

from geoalchemy2 import Geography
from geoalchemy2.elements import WKBElement
from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Enum,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import ARRAY, CITEXT, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base
from app.enums import (
    ActivityCategory,
    ActivityStatus,
    ActivityVisibility,
    ParticipantState,
    PhotoStatus,
    PhotoVisibility,
    ReportReason,
    ReportState,
    ReportTargetType,
    UserStatus,
    WindowType,
)


def _uuid_pk() -> Mapped[uuid.UUID]:
    return mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)


def _created_at() -> Mapped[datetime]:
    return mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class Campus(Base):
    __tablename__ = "campuses"

    id: Mapped[uuid.UUID] = _uuid_pk()
    name: Mapped[str] = mapped_column(Text, nullable=False)
    email_domains: Mapped[list[str]] = mapped_column(ARRAY(String), nullable=False)
    geo_center: Mapped[WKBElement] = mapped_column(
        Geography(geometry_type="POINT", srid=4326), nullable=False
    )
    is_live: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("false"))


class User(Base):
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = _uuid_pk()
    edu_email: Mapped[str] = mapped_column(CITEXT, unique=True, nullable=False)
    email_verified_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    display_name: Mapped[str | None] = mapped_column(Text, nullable=True)
    photo_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    bio: Mapped[str | None] = mapped_column(Text, nullable=True)
    expo_push_token: Mapped[str | None] = mapped_column(Text, nullable=True)
    campus_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("campuses.id"), nullable=False, index=True
    )
    reputation_score: Mapped[float] = mapped_column(Numeric, nullable=False, server_default="0")
    status: Mapped[UserStatus] = mapped_column(
        Enum(UserStatus, native_enum=False, create_constraint=True, length=20),
        nullable=False,
        server_default=UserStatus.active.value,
    )
    created_at: Mapped[datetime] = _created_at()


class Interest(Base):
    __tablename__ = "interests"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    label: Mapped[str] = mapped_column(Text, unique=True, nullable=False)


class UserInterest(Base):
    __tablename__ = "user_interests"

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    interest_id: Mapped[int] = mapped_column(
        ForeignKey("interests.id", ondelete="CASCADE"), primary_key=True
    )


class Friendship(Base):
    __tablename__ = "friendships"
    __table_args__ = (
        CheckConstraint("user_id <> friend_id", name="ck_friendships_not_self"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    friend_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    created_at: Mapped[datetime] = _created_at()


class Activity(Base):
    __tablename__ = "activities"

    id: Mapped[uuid.UUID] = _uuid_pk()
    creator_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), nullable=False)
    campus_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("campuses.id"), nullable=False, index=True
    )
    title: Mapped[str] = mapped_column(Text, nullable=False)
    category: Mapped[ActivityCategory] = mapped_column(
        Enum(ActivityCategory, native_enum=False, create_constraint=True, length=20), nullable=False
    )
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    place_label: Mapped[str] = mapped_column(Text, nullable=False)
    geo: Mapped[WKBElement | None] = mapped_column(
        Geography(geometry_type="POINT", srid=4326), nullable=True
    )
    starts_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    # ends_at drives photo unlock; required.
    ends_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    window_type: Mapped[WindowType] = mapped_column(
        Enum(WindowType, native_enum=False, create_constraint=True, length=20), nullable=False
    )
    max_participants: Mapped[int] = mapped_column(Integer, nullable=False)
    visibility: Mapped[ActivityVisibility] = mapped_column(
        Enum(ActivityVisibility, native_enum=False, create_constraint=True, length=20),
        nullable=False,
        server_default=ActivityVisibility.campus.value,
    )
    status: Mapped[ActivityStatus] = mapped_column(
        Enum(ActivityStatus, native_enum=False, create_constraint=True, length=20),
        nullable=False,
        server_default=ActivityStatus.open.value,
    )
    created_at: Mapped[datetime] = _created_at()


class ActivityParticipant(Base):
    __tablename__ = "activity_participants"

    activity_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("activities.id", ondelete="CASCADE"), primary_key=True
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    state: Mapped[ParticipantState] = mapped_column(
        Enum(ParticipantState, native_enum=False, create_constraint=True, length=20),
        nullable=False,
        server_default=ParticipantState.requested.value,
    )
    joined_at: Mapped[datetime] = _created_at()


class Message(Base):
    __tablename__ = "messages"

    id: Mapped[uuid.UUID] = _uuid_pk()
    activity_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("activities.id", ondelete="CASCADE"), nullable=False, index=True
    )
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = _created_at()


class Photo(Base):
    __tablename__ = "photos"

    id: Mapped[uuid.UUID] = _uuid_pk()
    activity_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("activities.id", ondelete="CASCADE"), nullable=False, index=True
    )
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), nullable=False)
    storage_key: Mapped[str] = mapped_column(Text, nullable=False)
    captured_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    # Set = activities.ends_at; gates photo unlock server-side.
    unlocks_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    visibility: Mapped[PhotoVisibility] = mapped_column(
        Enum(PhotoVisibility, native_enum=False, create_constraint=True, length=20),
        nullable=False,
        server_default=PhotoVisibility.private.value,
    )
    status: Mapped[PhotoStatus] = mapped_column(
        Enum(PhotoStatus, native_enum=False, create_constraint=True, length=20),
        nullable=False,
        server_default=PhotoStatus.locked.value,
    )


class Report(Base):
    __tablename__ = "reports"

    id: Mapped[uuid.UUID] = _uuid_pk()
    reporter_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), nullable=False)
    target_type: Mapped[ReportTargetType] = mapped_column(
        Enum(ReportTargetType, native_enum=False, create_constraint=True, length=20), nullable=False
    )
    target_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    reason: Mapped[ReportReason] = mapped_column(
        Enum(ReportReason, native_enum=False, create_constraint=True, length=20), nullable=False
    )
    detail: Mapped[str | None] = mapped_column(Text, nullable=True)
    state: Mapped[ReportState] = mapped_column(
        Enum(ReportState, native_enum=False, create_constraint=True, length=20),
        nullable=False,
        server_default=ReportState.open.value,
    )
    created_at: Mapped[datetime] = _created_at()


class Block(Base):
    __tablename__ = "blocks"

    blocker_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    blocked_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
