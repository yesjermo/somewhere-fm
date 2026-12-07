from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, field_validator

Color = Literal["blue", "green", "yellow", "purple", "pink", "orange"]
ListenTime = Literal["early morning", "afternoon", "evening", "after midnight", "throughout the day"]
ListenerType = Literal["i repeat the same songs", "i constantly discover new artists", "i listen based on my mood", "i listen to complete albums", "a little bit of everything"]
LookingFor = Literal["someone with similar taste", "someone completely unexpected", "new friends", "concert buddies", "people at my university", "just curious"]
Mood = Literal["calm", "euphoric", "nostalgic", "restless", "heartbroken", "focused", "sleepy"]


class TrackIn(BaseModel):
    artist: str = Field(min_length=1, max_length=200)
    title: str = Field(min_length=1, max_length=300)


class OnboardingIn(BaseModel):
    alias: str = Field(min_length=1, max_length=24)
    adult_confirmed: bool
    age: int | None = Field(default=None, ge=18, le=120)
    show_age: bool = False
    country: str | None = Field(default=None, max_length=64)
    city: str | None = Field(default=None, max_length=64)
    tz_offset_min: int = Field(default=0, ge=-720, le=840)
    university: str | None = Field(default=None, max_length=128)
    zodiac: str | None = Field(default=None, max_length=16)
    languages: list[str] = Field(default_factory=list, max_length=8)
    artists: list[str] = Field(min_length=1, max_length=10)
    tracks: list[TrackIn] = Field(default_factory=list, max_length=10)
    genres: list[str] = Field(default_factory=list, max_length=10)
    albums: list[str] = Field(default_factory=list, max_length=10)
    listen_times: list[ListenTime] = Field(default_factory=list)
    listener_type: ListenerType | None = None
    looking_for: list[LookingFor] = Field(default_factory=list)
    color: Color = "blue"
    illustration: str | None = Field(default=None, max_length=32)
    bio: str | None = Field(default=None, max_length=280)
    accepts_postcards: bool = True
    discovery_consent: bool = False

    @field_validator("alias")
    @classmethod
    def alias_clean(cls, v: str) -> str:
        v = " ".join(v.split()).lower()
        if "@" in v or "http" in v:
            raise ValueError("keep your alias anonymous: no emails or links")
        return v

    @field_validator("artists")
    @classmethod
    def artists_clean(cls, v: list[str]) -> list[str]:
        out = [a.strip() for a in v if a and a.strip()]
        if not out:
            raise ValueError("add at least one artist")
        return out


class ProfilePatch(BaseModel):
    alias: str | None = Field(default=None, min_length=1, max_length=24)
    handle: str | None = Field(default=None, pattern=r"^[a-z0-9][a-z0-9_.-]{2,23}$")
    show_age: bool | None = None
    city: str | None = Field(default=None, max_length=64)
    country: str | None = Field(default=None, max_length=64)
    university: str | None = Field(default=None, max_length=128)
    color: Color | None = None
    bio: str | None = Field(default=None, max_length=280)
    discoverable: bool | None = None
    accepts_postcards: bool | None = None
    visibility: dict[str, Literal["public", "matches", "hidden"]] | None = None


class PreferencesPatch(BaseModel):
    artists: list[str] | None = Field(default=None, max_length=10)
    tracks: list[TrackIn] | None = Field(default=None, max_length=10)
    listen_times: list[ListenTime] | None = None
    listener_type: ListenerType | None = None
    looking_for: list[LookingFor] | None = None
    languages: list[str] | None = None


class SessionIn(BaseModel):
    artist: str = Field(min_length=1, max_length=200)
    title: str = Field(min_length=1, max_length=300)
    mood: Mood | None = None


class PostcardIn(BaseModel):
    recipient_id: str = Field(min_length=1, max_length=32)
    body: str = Field(min_length=1, max_length=600)
    artist_ref: str | None = Field(default=None, max_length=200)
    track_ref: str | None = Field(default=None, max_length=300)
    link: str | None = Field(default=None, max_length=500)
    prompt: str | None = Field(default=None, max_length=200)
    stamp: Literal["moon", "cassette", "wave", "star", "headphones", "flower"] = "moon"
    draft: bool = False

    @field_validator("link")
    @classmethod
    def link_allowed(cls, v: str | None) -> str | None:
        if not v:
            return None
        allowed = ("https://open.spotify.com/", "https://music.apple.com/", "https://www.last.fm/", "https://bandcamp.com/", "https://music.youtube.com/", "https://soundcloud.com/")
        if not v.startswith(allowed) and ".bandcamp.com/" not in v:
            raise ValueError("links can point to spotify, apple music, last.fm, bandcamp, youtube music or soundcloud")
        return v


class PostcardPatch(BaseModel):
    status: Literal["accepted", "declined", "sent"] | None = None
    body: str | None = Field(default=None, max_length=600)


class FeedbackIn(BaseModel):
    target_id: str
    kind: Literal["accepted", "declined", "rating", "save", "not_interested"]
    value: float | None = Field(default=None, ge=0, le=5)
    context: dict = Field(default_factory=dict)


class BlockIn(BaseModel):
    target_id: str


class ReportIn(BaseModel):
    target_id: str
    reason: Literal["spam", "harassment", "inappropriate", "underage", "impersonation", "other"]
    details: str | None = Field(default=None, max_length=1000)
    postcard_id: str | None = None


class ExplorerIn(BaseModel):
    weights: dict[str, float] = Field(default_factory=dict)
    mmr_lambda: float = Field(default=0.75, ge=0, le=1)
    pool: int = Field(default=80, ge=5, le=400)
    k: int = Field(default=12, ge=1, le=40)
    horizon_blend: float | None = Field(default=None, ge=0, le=1)
    rank_by: Literal["mutual", "similarity"] = "mutual"
    use_graph: bool = True


class WrappedHalfIn(BaseModel):
    city: str | None = Field(default=None, max_length=64)
    country: str | None = Field(default=None, max_length=64)
    age: int | None = Field(default=None, ge=13, le=120)
    zodiac: str | None = Field(default=None, max_length=16)
    joined: str | None = Field(default=None, pattern=r"^\d{4}(-(0?[1-9]|1[0-2]))?$")
    artists: list[str] = Field(default_factory=list, max_length=5)
    genre: str | None = Field(default=None, max_length=48)

    @field_validator("artists")
    @classmethod
    def _artists(cls, v: list[str]) -> list[str]:
        return [a.strip()[:80] for a in v if a and a.strip()]


class WrappedCardIn(BaseModel):
    facts: WrappedHalfIn
    clues: WrappedHalfIn
    note: str | None = Field(default=None, max_length=200)
    public: bool = True
