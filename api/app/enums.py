from enum import StrEnum


class UserStatus(StrEnum):
    active = "active"
    suspended = "suspended"
    banned = "banned"


class ActivityCategory(StrEnum):
    # Casual campus-activity categories. Tunable; chosen as a small starter set.
    coffee = "coffee"
    food = "food"
    study = "study"
    sports = "sports"
    outdoors = "outdoors"
    games = "games"
    music = "music"
    arts = "arts"
    wellness = "wellness"
    other = "other"


class WindowType(StrEnum):
    today = "today"
    this_week = "this_week"
    scheduled = "scheduled"


class ActivityVisibility(StrEnum):
    campus = "campus"
    friends = "friends"


class ActivityStatus(StrEnum):
    open = "open"
    full = "full"
    active = "active"
    completed = "completed"
    cancelled = "cancelled"


class ParticipantState(StrEnum):
    requested = "requested"
    approved = "approved"
    declined = "declined"
    left = "left"
    attended = "attended"
    no_show = "no_show"


class PhotoVisibility(StrEnum):
    private = "private"
    profile = "profile"
    campus = "campus"


class PhotoStatus(StrEnum):
    locked = "locked"
    unlocked = "unlocked"
    removed = "removed"


class ReportTargetType(StrEnum):
    user = "user"
    activity = "activity"
    message = "message"
    photo = "photo"


class ReportReason(StrEnum):
    # Tunable starter set.
    spam = "spam"
    harassment = "harassment"
    inappropriate = "inappropriate"
    safety = "safety"
    other = "other"


class ReportState(StrEnum):
    open = "open"
    reviewing = "reviewing"
    actioned = "actioned"
    dismissed = "dismissed"
