"""Relational schema. Synthetic demo data lives in datasets/, never in these tables."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


def _uuid() -> str:
    return uuid.uuid4().hex


def _now() -> datetime:
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


class Timestamped:
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, onupdate=_now, nullable=False)


class User(Base, Timestamped):
    __tablename__ = "users"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    # sha256 of the device token; the raw token is only returned once, at creation
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    auth_provider: Mapped[str] = mapped_column(String(32), default="device")
    external_auth_id: Mapped[str | None] = mapped_column(String(128), unique=True)
    is_adult: Mapped[bool] = mapped_column(Boolean, default=False)
    status: Mapped[str] = mapped_column(String(16), default="active")  # active | suspended
    profile: Mapped["Profile"] = relationship(back_populates="user", uselist=False, cascade="all, delete-orphan")


class Profile(Base, Timestamped):
    __tablename__ = "profiles"
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    alias: Mapped[str] = mapped_column(String(32))
    # public, shareable name for /u/<handle>; unique, lowercase
    handle: Mapped[str | None] = mapped_column(String(24), unique=True, index=True)
    age: Mapped[int | None] = mapped_column(Integer)
    show_age: Mapped[bool] = mapped_column(Boolean, default=False)
    city: Mapped[str | None] = mapped_column(String(64))
    country: Mapped[str | None] = mapped_column(String(64))
    region: Mapped[str | None] = mapped_column(String(64))
    tz_offset_min: Mapped[int] = mapped_column(Integer, default=0)
    university: Mapped[str | None] = mapped_column(String(128))
    zodiac: Mapped[str | None] = mapped_column(String(16))
    color: Mapped[str] = mapped_column(String(16), default="blue")
    illustration: Mapped[str | None] = mapped_column(String(32))
    bio: Mapped[str | None] = mapped_column(String(280))
    discoverable: Mapped[bool] = mapped_column(Boolean, default=False)
    accepts_postcards: Mapped[bool] = mapped_column(Boolean, default=True)
    visibility: Mapped[dict] = mapped_column(JSON, default=dict)  # field -> public | matches | hidden
    user: Mapped[User] = relationship(back_populates="profile")
    __table_args__ = (CheckConstraint("age IS NULL OR age >= 18", name="ck_profile_adult_age"),)


class Artist(Base):
    __tablename__ = "artists"
    id: Mapped[str] = mapped_column(String(96), primary_key=True)
    name: Mapped[str] = mapped_column(String(200))
    normalized_name: Mapped[str] = mapped_column(String(200), unique=True, index=True)
    source: Mapped[str] = mapped_column(String(32), default="user")  # user | import | provider
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class Genre(Base):
    __tablename__ = "genres"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(64), unique=True)
    parent_id: Mapped[str | None] = mapped_column(ForeignKey("genres.id"))


class ArtistGenre(Base):
    __tablename__ = "artist_genres"
    artist_id: Mapped[str] = mapped_column(ForeignKey("artists.id", ondelete="CASCADE"), primary_key=True)
    genre_id: Mapped[str] = mapped_column(ForeignKey("genres.id", ondelete="CASCADE"), primary_key=True)


class Track(Base):
    __tablename__ = "tracks"
    id: Mapped[str] = mapped_column(String(160), primary_key=True)
    artist_id: Mapped[str] = mapped_column(ForeignKey("artists.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(300))
    track_key: Mapped[str] = mapped_column(String(400), unique=True, index=True)
    album: Mapped[str | None] = mapped_column(String(300))


class ListeningEvent(Base):
    __tablename__ = "listening_events"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    track_id: Mapped[str] = mapped_column(String(160))
    artist_id: Mapped[str] = mapped_column(String(96))
    played_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    tz_offset_min: Mapped[int] = mapped_column(Integer, default=0)
    duration_s: Mapped[float | None] = mapped_column(Float)
    import_id: Mapped[str | None] = mapped_column(ForeignKey("imports.id", ondelete="CASCADE"), index=True)
    __table_args__ = (
        UniqueConstraint("user_id", "track_id", "played_at", name="uq_event_dedupe"),
        Index("ix_events_user_time", "user_id", "played_at"),
    )


class UserPreference(Base, Timestamped):
    __tablename__ = "user_preferences"
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    artists: Mapped[list] = mapped_column(JSON, default=list)  # ordered artist ids
    tracks: Mapped[list] = mapped_column(JSON, default=list)  # ordered track ids
    genres: Mapped[list] = mapped_column(JSON, default=list)
    albums: Mapped[list] = mapped_column(JSON, default=list)
    listen_times: Mapped[list] = mapped_column(JSON, default=list)
    listener_type: Mapped[str | None] = mapped_column(String(64))
    looking_for: Mapped[list] = mapped_column(JSON, default=list)
    languages: Mapped[list] = mapped_column(JSON, default=list)


class FeatureSnapshot(Base):
    __tablename__ = "feature_snapshots"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[str] = mapped_column(String(32), index=True)
    feature_version: Mapped[str] = mapped_column(String(32))
    kind: Mapped[str] = mapped_column(String(32), default="profile")  # profile | time_capsule
    features: Mapped[dict] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class UserEmbedding(Base):
    """Authorised vector representation. On Postgres the migration adds a pgvector column."""

    __tablename__ = "user_embeddings"
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    model_version_id: Mapped[str] = mapped_column(ForeignKey("model_versions.id"), primary_key=True)
    embedding: Mapped[list] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class Recommendation(Base):
    __tablename__ = "recommendations"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    viewer_id: Mapped[str] = mapped_column(String(32), index=True)  # may be a synthetic id in demo mode
    candidate_id: Mapped[str] = mapped_column(String(32))
    mode: Mapped[str] = mapped_column(String(16))
    rank: Mapped[int] = mapped_column(Integer)
    similarity: Mapped[float] = mapped_column(Float)
    mutual: Mapped[float] = mapped_column(Float)
    coverage: Mapped[float] = mapped_column(Float)
    model_version: Mapped[str] = mapped_column(String(32))
    shown_on: Mapped[str] = mapped_column(String(10))  # yyyy-mm-dd, for daily stranger and "already seen"
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    __table_args__ = (UniqueConstraint("viewer_id", "candidate_id", "mode", "shown_on", name="uq_rec_daily"),)


class MatchExplanation(Base):
    __tablename__ = "match_explanations"
    recommendation_id: Mapped[int] = mapped_column(ForeignKey("recommendations.id", ondelete="CASCADE"), primary_key=True)
    components: Mapped[dict] = mapped_column(JSON)
    sentences: Mapped[list] = mapped_column(JSON)


class ListeningSession(Base):
    __tablename__ = "listening_sessions"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(String(32), index=True)
    artist_name: Mapped[str] = mapped_column(String(200))
    track_title: Mapped[str] = mapped_column(String(300))
    mood: Mapped[str | None] = mapped_column(String(24))
    region: Mapped[str | None] = mapped_column(String(64))
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Connection(Base):
    __tablename__ = "connections"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_a: Mapped[str] = mapped_column(String(32), index=True)
    user_b: Mapped[str] = mapped_column(String(32), index=True)
    status: Mapped[str] = mapped_column(String(16), default="saved")  # saved | pending | mutual | ended
    contact_shared: Mapped[bool] = mapped_column(Boolean, default=False)
    similarity_at_connect: Mapped[float | None] = mapped_column(Float)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    __table_args__ = (UniqueConstraint("user_a", "user_b", name="uq_connection_pair"),)


class Postcard(Base):
    __tablename__ = "postcards"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    sender_id: Mapped[str] = mapped_column(String(32), index=True)
    recipient_id: Mapped[str] = mapped_column(String(32), index=True)
    body: Mapped[str] = mapped_column(String(600))
    artist_ref: Mapped[str | None] = mapped_column(String(200))
    track_ref: Mapped[str | None] = mapped_column(String(300))
    link: Mapped[str | None] = mapped_column(String(500))
    prompt: Mapped[str | None] = mapped_column(String(200))
    stamp: Mapped[str] = mapped_column(String(24), default="moon")
    from_region: Mapped[str | None] = mapped_column(String(64))
    to_region: Mapped[str | None] = mapped_column(String(64))
    status: Mapped[str] = mapped_column(String(16), default="sent")  # draft | sent | accepted | declined
    simulated: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    __table_args__ = (Index("ix_postcards_recipient_status", "recipient_id", "status"),)


class FeedbackEvent(Base):
    __tablename__ = "feedback_events"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[str] = mapped_column(String(32), index=True)
    target_id: Mapped[str] = mapped_column(String(32))
    kind: Mapped[str] = mapped_column(String(32))  # accepted | declined | rating | reciprocal_postcard
    value: Mapped[float | None] = mapped_column(Float)
    context: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class Block(Base):
    __tablename__ = "blocks"
    blocker_id: Mapped[str] = mapped_column(String(32), primary_key=True)
    blocked_id: Mapped[str] = mapped_column(String(32), primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class Report(Base):
    __tablename__ = "reports"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    reporter_id: Mapped[str] = mapped_column(String(32), index=True)
    target_id: Mapped[str] = mapped_column(String(32), index=True)
    reason: Mapped[str] = mapped_column(String(32))
    details: Mapped[str | None] = mapped_column(Text)
    postcard_id: Mapped[str | None] = mapped_column(String(32))
    status: Mapped[str] = mapped_column(String(16), default="open")  # open | reviewing | actioned | dismissed
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class WrappedCard(Base, Timestamped):
    """A "find my wrapped twin" post: what the person's year-end twin card said, plus facts about
    themselves so their own twin can find them. Everything here is typed in by the person."""

    __tablename__ = "wrapped_cards"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(String(32), index=True)
    year: Mapped[int] = mapped_column(Integer)
    facts: Mapped[dict] = mapped_column(JSON, default=dict)
    clues: Mapped[dict] = mapped_column(JSON, default=dict)
    note: Mapped[str | None] = mapped_column(String(200))
    public: Mapped[bool] = mapped_column(Boolean, default=True)
    __table_args__ = (UniqueConstraint("user_id", "year", name="uq_wrapped_cards_user_year"),)


class Consent(Base):
    __tablename__ = "consents"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    kind: Mapped[str] = mapped_column(String(32))  # discovery | adult_attestation | import_processing | notifications
    granted: Mapped[bool] = mapped_column(Boolean)
    policy_version: Mapped[str] = mapped_column(String(16), default="2026-12")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class Import(Base):
    __tablename__ = "imports"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    filename: Mapped[str] = mapped_column(String(200))
    format: Mapped[str] = mapped_column(String(8))
    status: Mapped[str] = mapped_column(String(16), default="previewed")  # previewed | committed | cancelled
    mapping: Mapped[dict] = mapped_column(JSON, default=dict)
    stats: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class ModelVersion(Base):
    __tablename__ = "model_versions"
    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    kind: Mapped[str] = mapped_column(String(32))  # baseline | svd | two_tower ...
    config: Mapped[dict] = mapped_column(JSON, default=dict)
    metrics: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
