import uuid
from datetime import datetime

from pydantic import (
    BaseModel,
    EmailStr,
    Field,
    HttpUrl,
    TypeAdapter,
    field_validator,
    model_validator,
)

from app.enums import (
    ActivityCategory,
    ActivityVisibility,
    PhotoVisibility,
    ReportReason,
    ReportTargetType,
    WindowType,
)


class RequestOtpIn(BaseModel):
    edu_email: EmailStr


class DetailOut(BaseModel):
    detail: str


class VerifyOtpIn(BaseModel):
    edu_email: EmailStr
    code: str = Field(pattern=r"^\d{6}$")


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"


class CampusOut(BaseModel):
    id: uuid.UUID
    name: str


class InterestOut(BaseModel):
    id: int
    label: str


class MeOut(BaseModel):
    id: uuid.UUID
    edu_email: EmailStr
    display_name: str | None
    photo_url: str | None
    bio: str | None
    campus: CampusOut
    interests: list[InterestOut]


class MeUpdateIn(BaseModel):
    display_name: str | None = Field(default=None, max_length=80)
    photo_url: str | None = Field(default=None, max_length=2048)
    bio: str | None = Field(default=None, max_length=500)
    interest_ids: list[int] | None = None

    @field_validator("photo_url")
    @classmethod
    def _https_photo_url(cls, value: str | None) -> str | None:
        if value is None:
            return None
        url = TypeAdapter(HttpUrl).validate_python(value)
        if url.scheme != "https":
            raise ValueError("photo_url must use https")
        return value


class PushTokenIn(BaseModel):
    token: str = Field(min_length=1, max_length=256)


class ActivityCreateIn(BaseModel):
    title: str = Field(min_length=1, max_length=120)
    category: ActivityCategory
    description: str | None = Field(default=None, max_length=1000)
    place_label: str = Field(min_length=1, max_length=120)
    lat: float | None = Field(default=None, ge=-90, le=90)
    lon: float | None = Field(default=None, ge=-180, le=180)
    starts_at: datetime | None = None
    ends_at: datetime
    window_type: WindowType
    max_participants: int = Field(ge=2, le=50)
    visibility: ActivityVisibility = ActivityVisibility.campus

    @model_validator(mode="after")
    def _check(self) -> "ActivityCreateIn":
        if (self.lat is None) != (self.lon is None):
            raise ValueError("lat and lon must be provided together")
        if self.starts_at is not None and self.starts_at >= self.ends_at:
            raise ValueError("starts_at must be before ends_at")
        return self


class ActivityUpdateIn(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=120)
    description: str | None = Field(default=None, max_length=1000)
    place_label: str | None = Field(default=None, min_length=1, max_length=120)
    lat: float | None = Field(default=None, ge=-90, le=90)
    lon: float | None = Field(default=None, ge=-180, le=180)
    starts_at: datetime | None = None
    ends_at: datetime | None = None
    window_type: WindowType | None = None
    max_participants: int | None = Field(default=None, ge=2, le=50)
    visibility: ActivityVisibility | None = None
    # Only self-cancellation is allowed via PATCH; other statuses are system-managed.
    cancel: bool = False


class CreatorOut(BaseModel):
    id: uuid.UUID
    display_name: str | None
    photo_url: str | None


class ParticipantOut(BaseModel):
    user_id: uuid.UUID
    display_name: str | None
    photo_url: str | None
    state: str


class ActivityDetailOut(BaseModel):
    id: uuid.UUID
    title: str
    category: ActivityCategory
    description: str | None
    place_label: str
    starts_at: datetime | None
    ends_at: datetime
    window_type: WindowType
    max_participants: int
    visibility: ActivityVisibility
    status: str
    going_count: int
    spots_left: int
    creator: CreatorOut
    created_at: datetime
    # Who's going (approved/attended). `pending` is creator-only (else empty).
    participants: list[ParticipantOut]
    pending: list[ParticipantOut]
    # The viewer's own participation state, or None if not involved.
    viewer_state: str | None


class MessageCreateIn(BaseModel):
    body: str = Field(min_length=1, max_length=2000)


class MessageOut(BaseModel):
    id: uuid.UUID
    activity_id: uuid.UUID
    user_id: uuid.UUID
    author_display_name: str | None
    body: str
    created_at: datetime


class PhotoOut(BaseModel):
    id: uuid.UUID
    activity_id: uuid.UUID
    user_id: uuid.UUID
    captured_at: datetime
    unlocks_at: datetime
    visibility: PhotoVisibility
    locked: bool
    # Present only once unlocked AND the caller is allowed to see it.
    url: str | None


class PhotoVisibilityIn(BaseModel):
    visibility: PhotoVisibility


class MemoryOut(BaseModel):
    id: uuid.UUID
    activity_id: uuid.UUID
    activity_title: str
    captured_at: datetime
    unlocks_at: datetime
    visibility: PhotoVisibility
    url: str


class BlockIn(BaseModel):
    blocked_id: uuid.UUID


class BlockedUserOut(BaseModel):
    user_id: uuid.UUID
    display_name: str | None


class FriendOut(BaseModel):
    id: uuid.UUID
    display_name: str | None
    photo_url: str | None


class ReportIn(BaseModel):
    target_type: ReportTargetType
    target_id: uuid.UUID
    reason: ReportReason
    detail: str | None = Field(default=None, max_length=1000)


class ReportOut(BaseModel):
    id: uuid.UUID
    state: str


class FeedCardOut(BaseModel):
    id: uuid.UUID
    title: str
    category: ActivityCategory
    place_label: str
    starts_at: datetime | None
    ends_at: datetime
    window_type: WindowType
    status: str
    going_count: int
    max_participants: int
    spots_left: int
    creator_display_name: str | None
    reasons: list[str]
    score: float
